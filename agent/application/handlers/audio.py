"""Handler for voice notes and other audio messages."""

from __future__ import annotations

import logging

from agent.application.handlers.base import MessageHandler, MessageHandlerRegistry
from agent.constants.categories import MessageKind
from agent.constants.errors import ErrorMessage
from agent.constants.logs import LogMessage
from agent.core.errors import AudioTooLongError, PermanentIntegrationError
from agent.domain.models import HandlerOutcome, InboundMessage

LOGGER = logging.getLogger(__name__)


@MessageHandlerRegistry.register(MessageKind.AUDIO)
class VoiceNoteHandler(MessageHandler):
    """Downloads a voice note, has it understood (transcript included), and proposes what it asks for.

    A voice note over the size cap gets a polite "please keep it shorter" reply instead.
    """

    def handle(self, message: InboundMessage) -> HandlerOutcome:
        if not message.media_id:
            raise PermanentIntegrationError(ErrorMessage.MEDIA_ID_MISSING)
        services = self.services
        try:
            # Downloaded on every attempt: the chat apps' media addresses live from five minutes to an hour.
            clip = services.messenger.download_media(message.media_id)
        except AudioTooLongError:
            LOGGER.info(LogMessage.AUDIO_TOO_LONG)
            services.messenger.send_text(message.sender, services.composer.audio_too_long())
            return HandlerOutcome()
        return services.planner.plan_from(message, text=None, audio=clip)
