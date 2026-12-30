"""The webhook side and the worker side wired the way ServiceContainer wires them, with fakes in place of the chat apps and Google."""

from __future__ import annotations

import unittest
from unittest import mock

from agent.application.change_applier import ChangeApplier
from agent.application.change_planner import ChangePlanner
from agent.application.clash_finder import ClashFinder
from agent.application.handlers.base import HandlerServices
from agent.application.handlers.factory import HandlerFactory
from agent.application.intake import WebhookIntake
from agent.application.pipeline import MessagePipeline
from agent.application.reply_composer import ReplyComposer
from agent.constants.buttons import ButtonId
from agent.constants.categories import Intent, MessageKind
from agent.constants.channels import ChannelName
from agent.core.config import SettingsLoader
from agent.core.errors import AgentError
from agent.domain.change_builder import ProposedChangeBuilder
from agent.domain.codec import InboundMessageCodec
from agent.domain.colour_policy import ColourPolicy
from agent.domain.event_drafts import EventDraftBuilder
from agent.domain.event_identity import EventIdentity
from agent.domain.memory_policy import MemoryPolicy
from agent.domain.models import ActionItem, ChangeRequest, ExtractionResult, HandlerOutcome, InboundMessage
from agent.domain.scheduling import EventTimePolicy
from agent.interface.endpoints import WebhookEndpoint, WorkerEndpoint
from agent.interface.http_entrypoints import HttpEntrypoints
from agent.ports.channel import ChannelFactory
from agent.ports.messenger import Messenger
from tests.constants.framework import FrameworkSample
from tests.constants.settings import SampleSettings
from tests.constants.values import SampleValue
from tests.support.fakes import (
    FakeCalendar,
    FakeConversationStore,
    FakeExtractor,
    FakeLedger,
    FakeMessenger,
    FakeQueue,
    FixedClock,
)
from tests.support.samples import SampleData


class WebhookHarness:
    """The public webhook of one chat app (intake and endpoint) with a fake ledger and queue; only the sample sender is allowed."""

    def __init__(self, channel_name: str = ChannelName.WHATSAPP) -> None:
        self.ledger = FakeLedger()
        self.queue = FakeQueue()
        webhook = ChannelFactory().create(channel_name, SettingsLoader(SampleSettings.WEBHOOKS)).webhook()
        self.intake = WebhookIntake(webhook, self.ledger, self.queue)
        self.endpoint = WebhookEndpoint(self.intake)


class WorkerHarness:
    """The private worker (pipeline, handlers and endpoint) with fakes for the chat app, Calendar, Firestore and Gemini.

    Pass `items` for a message that asks for new events, or `results` for the model's
    answers in order (the last one repeats). Pass `messenger` to see what a real one sends.
    """

    def __init__(
        self,
        items: tuple[ActionItem, ...] = (),
        transcript: str | None = None,
        extractor_error: AgentError | None = None,
        results: tuple[ExtractionResult, ...] = (),
        messenger: Messenger | None = None,
    ) -> None:
        self.messenger = messenger or FakeMessenger()
        self.calendar = FakeCalendar()
        self.ledger = FakeLedger()
        self.conversation = FakeConversationStore()
        creates = (ChangeRequest(Intent.CREATE, item=item) for item in items)
        answers = results or (SampleData.result(*creates, transcript=transcript),)
        self.extractor = FakeExtractor(*answers, error=extractor_error)
        self.clock = FixedClock()
        self.zone = SampleData.zone()
        self.composer = ReplyComposer()
        self.memory = MemoryPolicy()
        drafts = EventDraftBuilder(EventTimePolicy(), ColourPolicy(), EventIdentity(), self.zone.key)
        self.applier = ChangeApplier(
            self.calendar, self.conversation, self.ledger, self.messenger, self.composer, self.memory, self.clock, self.zone
        )
        self.planner = ChangePlanner(
            extractor=self.extractor,
            conversation=self.conversation,
            changes=ProposedChangeBuilder(drafts, self.memory),
            clashes=ClashFinder(self.calendar),
            applier=self.applier,
            messenger=self.messenger,
            composer=self.composer,
            clock=self.clock,
            zone=self.zone,
        )
        self.services = HandlerServices(
            messenger=self.messenger,
            calendar=self.calendar,
            ledger=self.ledger,
            conversation=self.conversation,
            planner=self.planner,
            applier=self.applier,
            memory=self.memory,
            composer=self.composer,
            clock=self.clock,
            zone=self.zone,
        )
        self.handlers = HandlerFactory(self.services)
        self.pipeline = MessagePipeline(self.handlers, self.messenger, self.ledger, self.composer)
        self.codec = InboundMessageCodec()
        self.endpoint = WorkerEndpoint(self.pipeline, self.codec)

    def send(self, message: InboundMessage | None = None) -> HandlerOutcome | None:
        """Run a message (by default the sample text, claimed by the webhook first) through the worker."""
        message = message or SampleData.message()
        self.ledger.claim(message)
        return self.pipeline.process(message, final_attempt=False)

    def tap(
        self,
        button_id: str | None,
        sender: str = SampleValue.SENDER,
        message_id: str = SampleValue.TAP_MESSAGE_ID,
    ) -> HandlerOutcome | None:
        """Run a tap on `button_id` through the worker, claimed by the webhook first like any message."""
        tap = SampleData.message(
            message_id=message_id, sender=sender, kind=MessageKind.BUTTON_REPLY, text=None, button_id=button_id
        )
        self.ledger.claim(tap)
        return self.pipeline.process(tap, final_attempt=False)

    def yes(self, message_id: str = SampleValue.MESSAGE_ID) -> HandlerOutcome | None:
        """Tap Yes on the proposal made for `message_id`."""
        return self.tap(ButtonId.YES.format(message_id))


class StubContainer:
    """Hands HttpEntrypoints the harness endpoints instead of building real clients."""

    def __init__(self) -> None:
        self.worker_endpoint = WorkerHarness().endpoint

    def webhook_endpoint(self, channel_name: str) -> WebhookEndpoint:
        """The webhook of one chat app, with a fake ledger and queue."""
        return WebhookHarness(channel_name).endpoint

    @classmethod
    def install(cls, test: unittest.TestCase) -> None:
        """Make HttpEntrypoints use a stub container until `test` ends."""
        swap = mock.patch.object(HttpEntrypoints, FrameworkSample.CONTAINER_ATTRIBUTE, cls())
        swap.start()
        test.addCleanup(swap.stop)
