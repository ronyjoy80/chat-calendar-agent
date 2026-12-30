"""Composition root: builds every object the Cloud Run functions need."""

from __future__ import annotations

from functools import cached_property
from zoneinfo import ZoneInfo

from google.cloud import firestore, tasks_v2

# Importing the handlers, the Gemini adapter and the chat apps registers them with their registries.
import agent.application.handlers  # noqa: F401
from agent.adapters.calendar.google_calendar import GoogleCalendarGateway
from agent.adapters.cloud_tasks.queue import CloudTasksQueue
from agent.adapters.firestore.conversation_store import FirestoreConversationStore
from agent.adapters.firestore.ledger import FirestoreMessageLedger
from agent.adapters.gemini import extractor as gemini_extractor  # noqa: F401
from agent.adapters.google_errors import GoogleApiErrorMapper
from agent.adapters.routing_messenger import RoutingMessenger
from agent.adapters.telegram import channel as telegram_channel  # noqa: F401
from agent.adapters.whatsapp import channel as whatsapp_channel  # noqa: F401
from agent.application.change_applier import ChangeApplier
from agent.application.change_planner import ChangePlanner
from agent.application.clash_finder import ClashFinder
from agent.application.handlers.base import HandlerServices
from agent.application.handlers.factory import HandlerFactory
from agent.application.intake import WebhookIntake
from agent.application.pipeline import MessagePipeline
from agent.application.reply_composer import ReplyComposer
from agent.core.config import SettingsLoader
from agent.core.observability import LoggingSetup
from agent.domain.change_builder import ProposedChangeBuilder
from agent.domain.change_requests import ExtractionAnswerReader
from agent.domain.clock import Clock
from agent.domain.codec import InboundMessageCodec
from agent.domain.colour_policy import ColourPolicy
from agent.domain.event_drafts import EventDraftBuilder
from agent.domain.event_identity import EventIdentity
from agent.domain.memory_policy import MemoryPolicy
from agent.domain.scheduling import EventTimePolicy
from agent.interface.endpoints import WebhookEndpoint, WorkerEndpoint
from agent.ports.calendar import CalendarGateway
from agent.ports.channel import ChannelFactory
from agent.ports.conversation import ConversationStore
from agent.ports.extractor import ActionItemExtractor, ExtractorConfig, ExtractorFactory
from agent.ports.ledger import MessageLedger
from agent.ports.messenger import Messenger
from agent.ports.queue import WorkQueue
from agent.prompts.template import PromptTemplate


class ServiceContainer:
    """Builds each object once per Cloud Run instance, on first use, from settings (a lazy factory).

    Each function only touches the objects it needs, so the webhook never asks for the
    worker's secrets and the other way round. Tests can pass their own SettingsLoader.
    """

    def __init__(self, loader: SettingsLoader | None = None) -> None:
        self._loader = loader or SettingsLoader()
        self._webhooks: dict[str, WebhookEndpoint] = {}
        LoggingSetup.configure(self._loader.log_level())

    # Shared by both functions.

    @cached_property
    def clock(self) -> Clock:
        return Clock()

    @cached_property
    def google_errors(self) -> GoogleApiErrorMapper:
        return GoogleApiErrorMapper()

    @cached_property
    def codec(self) -> InboundMessageCodec:
        return InboundMessageCodec()

    @cached_property
    def firestore_client(self) -> firestore.Client:
        return firestore.Client(project=self._loader.project().project)

    @cached_property
    def ledger(self) -> MessageLedger:
        return FirestoreMessageLedger(self.firestore_client, self.clock, self.google_errors)

    # Webhook functions.

    @cached_property
    def queue(self) -> WorkQueue:
        return CloudTasksQueue(
            tasks_v2.CloudTasksClient(),
            self._loader.project(),
            self._loader.queue(),
            self.codec,
            self.google_errors,
        )

    def webhook_endpoint(self, channel_name: str) -> WebhookEndpoint:
        """The public webhook of one chat app, built on its first call."""
        if channel_name not in self._webhooks:
            webhook = ChannelFactory().create(channel_name, self._loader).webhook()
            self._webhooks[channel_name] = WebhookEndpoint(WebhookIntake(webhook, self.ledger, self.queue))
        return self._webhooks[channel_name]

    # Worker function.

    @cached_property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self._loader.calendar().time_zone)

    @cached_property
    def messenger(self) -> Messenger:
        channels = [ChannelFactory().create(name, self._loader) for name in self._loader.channels()]
        return RoutingMessenger({channel.id_prefix: channel.messenger() for channel in channels})

    @cached_property
    def extractor(self) -> ActionItemExtractor:
        settings = self._loader.gemini()
        config = ExtractorConfig(
            api_key=settings.api_key,
            model=settings.model,
            prompt=PromptTemplate(),
            answers=ExtractionAnswerReader(),
        )
        return ExtractorFactory().create(settings.extractor, config)

    @cached_property
    def calendar(self) -> CalendarGateway:
        return GoogleCalendarGateway.from_settings(self._loader.calendar())

    @cached_property
    def composer(self) -> ReplyComposer:
        return ReplyComposer()

    @cached_property
    def conversation(self) -> ConversationStore:
        return FirestoreConversationStore(self.firestore_client, self.clock, self.google_errors)

    @cached_property
    def memory(self) -> MemoryPolicy:
        return MemoryPolicy()

    @cached_property
    def applier(self) -> ChangeApplier:
        return ChangeApplier(
            calendar=self.calendar,
            conversation=self.conversation,
            ledger=self.ledger,
            messenger=self.messenger,
            composer=self.composer,
            memory=self.memory,
            clock=self.clock,
            zone=self.zone,
        )

    @cached_property
    def planner(self) -> ChangePlanner:
        drafts = EventDraftBuilder(
            timing=EventTimePolicy(),
            colours=ColourPolicy(),
            identity=EventIdentity(),
            time_zone=self.zone.key,
        )
        return ChangePlanner(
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

    @cached_property
    def handler_services(self) -> HandlerServices:
        return HandlerServices(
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

    @cached_property
    def pipeline(self) -> MessagePipeline:
        return MessagePipeline(HandlerFactory(self.handler_services), self.messenger, self.ledger, self.composer)

    @cached_property
    def worker_endpoint(self) -> WorkerEndpoint:
        return WorkerEndpoint(self.pipeline, self.codec)
