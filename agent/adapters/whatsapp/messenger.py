"""WhatsApp Cloud API implementation of the Messenger port."""

from __future__ import annotations

from collections.abc import Sequence

from agent.adapters.whatsapp.graph_client import GraphHttpClient
from agent.adapters.whatsapp.payloads import GraphMessageBuilder
from agent.constants.app import Separator
from agent.constants.errors import ErrorMessage
from agent.constants.gemini import MimeType
from agent.constants.limits import Limit
from agent.constants.logs import LogStageName
from agent.constants.whatsapp import GraphApi, WhatsAppField
from agent.core.decorators import LogStage
from agent.core.errors import AudioTooLongError, PermanentIntegrationError, ResponseTooLargeError
from agent.domain.models import AudioClip, ReplyButton
from agent.ports.messenger import Messenger


class WhatsAppMessenger(Messenger):
    """Talks to you through the bot's WhatsApp number: replies, tappable answers, reactions, read receipts and voice-note downloads."""

    def __init__(self, graph: GraphHttpClient, payloads: GraphMessageBuilder, phone_number_id: str) -> None:
        self._graph = graph
        self._payloads = payloads
        self._messages_path = GraphApi.MESSAGES_PATH.format(phone_number_id=phone_number_id)

    @LogStage(LogStageName.DOWNLOAD_MEDIA)
    def download_media(self, media_id: str) -> AudioClip:
        """Look up the voice note's temporary address (valid about 5 minutes) and download it."""
        meta = self._graph.get_json(GraphApi.MEDIA_PATH.format(media_id=media_id))
        size = meta.get(WhatsAppField.FILE_SIZE)
        if isinstance(size, int) and size > Limit.MAX_AUDIO_BYTES:
            raise AudioTooLongError(ErrorMessage.AUDIO_TOO_LONG.format(Limit.MAX_AUDIO_BYTES))
        url = meta.get(WhatsAppField.URL)
        if not isinstance(url, str) or not url:
            raise PermanentIntegrationError(ErrorMessage.MEDIA_URL_INVALID)
        try:
            data = self._graph.get_bytes(url, Limit.MAX_AUDIO_BYTES)
        except ResponseTooLargeError as error:
            raise AudioTooLongError(ErrorMessage.AUDIO_TOO_LONG.format(Limit.MAX_AUDIO_BYTES)) from error
        return AudioClip(data=data, mime_type=self._base_mime(meta.get(WhatsAppField.MIME_TYPE)))

    @LogStage(LogStageName.SEND_MESSAGE)
    def send_text(self, to: str, body: str) -> None:
        self._graph.post_json(self._messages_path, self._payloads.text(to, body))

    @LogStage(LogStageName.SEND_MESSAGE)
    def send_buttons(self, to: str, body: str, buttons: Sequence[ReplyButton]) -> None:
        self._graph.post_json(self._messages_path, self._payloads.buttons(to, body, buttons))

    @LogStage(LogStageName.SEND_MESSAGE)
    def react(self, to: str, message_id: str, emoji: str) -> None:
        self._graph.post_json(self._messages_path, self._payloads.reaction(to, message_id, emoji))

    def mark_read(self, message_id: str) -> None:
        self._graph.post_json(self._messages_path, self._payloads.read_receipt(message_id))

    def _base_mime(self, value: object) -> str:
        # "audio/ogg; codecs=opus" -> "audio/ogg"; Gemini wants the bare type.
        if not isinstance(value, str) or not value.strip():
            return MimeType.OGG
        return value.split(Separator.MIME_PARAMS)[0].strip()
