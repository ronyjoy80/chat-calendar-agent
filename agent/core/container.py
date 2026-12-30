"""Composition root: builds every object the two Cloud Run functions need."""

from __future__ import annotations

from functools import cached_property
from zoneinfo import ZoneInfo

from google.cloud import firestore, tasks_v2

# Importing the handlers package and the Gemini adapter registers them with their registries.
import agent.application.handlers  # noqa: F401
from agent.adapters.calendar.google_calendar import GoogleCalendarGateway
from agent.adapters.cloud_tasks.queue import CloudTasksQueue
from agent.adapters.firestore.conversation_store import FirestoreConversationStore
from agent.adapters.firestore.ledger import FirestoreMessageLedger
from agent.adapters.gemini import extractor as gemini_extractor  # noqa: F401
from agent.adapters.google_errors import GoogleApiErrorMapper
from agent.adapters.whatsapp.graph_client import GraphHttpClient
from agent.adapters.whatsapp.messenger import WhatsAppMessenger
from agent.adapters.whatsapp.payloads import GraphMessageBuilder
from agent.adapters.whatsapp.webhook_parser import WebhookPayloadParser
from agent.adapters.whatsapp.webhook_security import WebhookChallenge, WebhookSignature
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

    # Webhook function.

    @cached_property
    def queue(self) -> WorkQueue:
        return CloudTasksQueue(
            tasks_v2.CloudTasksClient(),
            self._loader.project(),
            self._loader.queue(),
            self.codec,
            self.google_errors,
        )

    @cached_property
    def intake(self) -> WebhookIntake:
        settings = self._loader.webhook()
        return WebhookIntake(
            signature_check=WebhookSignature(settings.app_secret),
            challenge=WebhookChallenge(settings.verify_token),
            parser=WebhookPayloadParser(),
            ledger=self.ledger,
            queue=self.queue,
            allowed_senders=settings.allowed_senders,
        )

    @cached_property
    def webhook_endpoint(self) -> WebhookEndpoint:
        return WebhookEndpoint(self.intake)

    # Worker function.

    @cached_property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self._loader.calendar().time_zone)

    @cached_property
    def messenger(self) -> Messenger:
        settings = self._loader.whatsapp_api()
        return WhatsAppMessenger(GraphHttpClient(settings), GraphMessageBuilder(), settings.phone_number_id)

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
