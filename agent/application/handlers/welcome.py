"""Handler for the first message a new chat opens with."""

from __future__ import annotations

from agent.application.handlers.base import MessageHandler, MessageHandlerRegistry
from agent.constants.categories import MessageKind
from agent.domain.models import HandlerOutcome, InboundMessage


@MessageHandlerRegistry.register(MessageKind.WELCOME)
class WelcomeHandler(MessageHandler):
    """Says what the agent does and how to ask for it, when you press Start or send /help."""

    def handle(self, message: InboundMessage) -> HandlerOutcome:
        self.services.messenger.send_text(message.sender, self.services.composer.welcome())
        return HandlerOutcome()
