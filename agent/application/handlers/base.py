"""The handler contract, the shared services every handler gets, and the handler registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from agent.application.change_applier import ChangeApplier
from agent.application.change_planner import ChangePlanner
from agent.application.reply_composer import ReplyComposer
from agent.core.registry import Registry
from agent.domain.clock import Clock
from agent.domain.memory_policy import MemoryPolicy
from agent.domain.models import HandlerOutcome, InboundMessage
from agent.ports.calendar import CalendarGateway
from agent.ports.conversation import ConversationStore
from agent.ports.ledger import MessageLedger
from agent.ports.messenger import Messenger


@dataclass(frozen=True, slots=True)
class HandlerServices:
    """Everything a message handler may use, handed over in one piece by the service container."""

    messenger: Messenger
    calendar: CalendarGateway
    ledger: MessageLedger
    conversation: ConversationStore
    planner: ChangePlanner
    applier: ChangeApplier
    memory: MemoryPolicy
    composer: ReplyComposer
    clock: Clock
    zone: ZoneInfo


class MessageHandler(ABC):
    """What the agent does with one kind of WhatsApp message (text, voice note, button tap...)."""

    def __init__(self, services: HandlerServices) -> None:
        self.services = services

    @abstractmethod
    def handle(self, message: InboundMessage) -> HandlerOutcome:
        """Handle `message`; raise TransientIntegrationError to have it tried again later."""


class MessageHandlerRegistry(Registry):
    """Handlers by message kind; a handler joins with @MessageHandlerRegistry.register(MessageKind.X)."""

    entry_type = MessageHandler
