"""Client for Telegram's Bot API."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import quote
from urllib.request import OpenerDirector

from agent.adapters.http.json_client import JsonHttpClient
from agent.constants.errors import ErrorMessage
from agent.constants.http import ServiceName
from agent.constants.telegram import TelegramApi, TelegramField
from agent.core.config import TelegramApiSettings
from agent.core.errors import PermanentIntegrationError


class TelegramBotClient:
    """Makes calls as your bot. The bot token is part of every address, so addresses stay inside this class."""

    def __init__(self, settings: TelegramApiSettings, opener: OpenerDirector | None = None) -> None:
        self._token = settings.bot_token
        self._http = JsonHttpClient(ServiceName.TELEGRAM, opener=opener)

    def call(self, method: str, parameters: Mapping[str, Any]) -> Any:
        """Call a Bot API method and return its result."""
        answer = self._http.post_json(TelegramApi.METHOD_URL.format(token=self._token, method=method), parameters)
        if answer.get(TelegramField.OK) is not True:
            raise PermanentIntegrationError(ErrorMessage.TELEGRAM_REFUSED.format(method, answer.get(TelegramField.ERROR_TEXT)))
        return answer.get(TelegramField.RESULT)

    def get_audio(self, file_path: str, stated_size: object) -> bytes:
        """Download a voice note from the path getFile handed out."""
        return self._http.get_audio(TelegramApi.FILE_URL.format(token=self._token, path=quote(file_path)), stated_size)
