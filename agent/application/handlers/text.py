"""Handler for typed (or forwarded) text messages."""

from __future__ import annotations

from agent.application.handlers.base import MessageHandler, MessageHandlerRegistry
from agent.constants.categories import MessageKind
from agent.constants.errors import ErrorMessage
from agent.constants.limits import Limit
from agent.core.errors import PermanentIntegrationError
from agent.domain.models import HandlerOutcome, InboundMessage


@MessageHandlerRegistry.register(MessageKind.TEXT)
class TextMessageHandler(MessageHandler):
    """Has a text message understood with what the agent remembers, and proposes what it asks for (or asks when unsure)."""

    def handle(self, message: InboundMessage) -> HandlerOutcome:
        if not message.text:
            raise PermanentIntegrationError(ErrorMessage.TEXT_MISSING)
        return self.services.planner.plan_from(message, text=message.text[: Limit.MAX_TEXT_CHARS], audio=None)
