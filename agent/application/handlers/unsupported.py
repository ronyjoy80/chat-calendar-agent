"""Handler for message types the agent does not read."""

from __future__ import annotations

from agent.application.handlers.base import MessageHandler, MessageHandlerRegistry
from agent.constants.categories import MessageKind
from agent.domain.models import HandlerOutcome, InboundMessage


@MessageHandlerRegistry.register(MessageKind.UNSUPPORTED)
class UnsupportedHandler(MessageHandler):
    """Tells you the agent reads text and voice notes only, when you send an image, sticker, location and so on."""

    def handle(self, message: InboundMessage) -> HandlerOutcome:
        self.services.messenger.send_text(message.sender, self.services.composer.unsupported())
        return HandlerOutcome()
