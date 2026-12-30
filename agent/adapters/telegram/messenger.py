"""Telegram implementation of the Messenger port."""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from pathlib import PurePosixPath
from typing import Any

from agent.adapters.telegram.bot_client import TelegramBotClient
from agent.adapters.telegram.ids import TelegramId
from agent.adapters.telegram.payloads import TelegramMessageBuilder
from agent.constants.audio import AudioType
from agent.constants.errors import ErrorMessage
from agent.constants.logs import LogMessage, LogStageName
from agent.constants.telegram import TelegramField, TelegramMethod
from agent.core.decorators import LogStage
from agent.core.errors import AgentError, PermanentIntegrationError
from agent.domain.models import AudioClip, ReplyButton
from agent.ports.messenger import Messenger

LOGGER = logging.getLogger(__name__)


class TelegramMessenger(Messenger):
    """Talks to you through your Telegram bot: replies, tappable answers, reactions, "typing…" and voice-note downloads.

    Reactions, "typing…" and tidying up tapped buttons are courtesies: when Telegram refuses
    one, it is logged and the work goes on.
    """

    def __init__(self, bot: TelegramBotClient, payloads: TelegramMessageBuilder) -> None:
        self._bot = bot
        self._payloads = payloads

    @LogStage(LogStageName.TELEGRAM_DOWNLOAD)
    def download_media(self, media_id: str) -> AudioClip:
        """Look up where the voice note is (the address is valid for at least an hour) and download it."""
        file = self._bot.call(TelegramMethod.GET_FILE, self._payloads.file(TelegramId.value(media_id)))
        path = file.get(TelegramField.FILE_PATH) if isinstance(file, Mapping) else None
        if not isinstance(path, str) or not path:
            raise PermanentIntegrationError(ErrorMessage.MEDIA_URL_INVALID)
        data = self._bot.get_audio(path, file.get(TelegramField.FILE_SIZE))
        # getFile does not state the media type; voice notes are Ogg files named .oga.
        mime_type = AudioType.BY_SUFFIX.get(PurePosixPath(path).suffix.lower(), AudioType.OGG)
        return AudioClip(data=data, mime_type=mime_type)

    @LogStage(LogStageName.TELEGRAM_SEND)
    def send_text(self, to: str, body: str) -> None:
        self._bot.call(TelegramMethod.SEND_MESSAGE, self._payloads.text(TelegramId.chat(to), body))

    @LogStage(LogStageName.TELEGRAM_SEND)
    def send_buttons(self, to: str, body: str, buttons: Sequence[ReplyButton]) -> None:
        self._bot.call(TelegramMethod.SEND_MESSAGE, self._payloads.buttons(TelegramId.chat(to), body, buttons))

    def react(self, to: str, message_id: str, emoji: str) -> None:
        self._courtesy(TelegramMethod.SET_REACTION, self._payloads.reaction(TelegramId.message(message_id), emoji))

    def mark_read(self, message_id: str) -> None:
        """Show "typing…"; for a tap, also end the button's waiting animation and take the buttons away."""
        ref = TelegramId.message(message_id)
        if ref.callback_id is not None:
            self._courtesy(TelegramMethod.ANSWER_CALLBACK, self._payloads.answered(ref.callback_id))
            self._courtesy(TelegramMethod.EDIT_BUTTONS, self._payloads.without_buttons(ref))
        self._courtesy(TelegramMethod.SEND_CHAT_ACTION, self._payloads.typing(ref.chat_id))

    def _courtesy(self, method: str, parameters: Mapping[str, Any]) -> None:
        try:
            self._bot.call(method, parameters)
        except AgentError as error:
            LOGGER.warning(LogMessage.COURTESY_FAILED, method, error)
