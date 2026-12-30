"""HTTPS client for a chat app's JSON API, built on the standard library."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import OpenerDirector, Request, build_opener

from agent.constants.app import Encoding
from agent.constants.errors import ErrorMessage
from agent.constants.http import ContentType, HttpHeader, HttpMethod, HttpStatus, UrlScheme
from agent.constants.limits import Limit
from agent.core.decorators import RetryOnTransient
from agent.core.errors import (
    AgentError,
    AudioTooLongError,
    PermanentIntegrationError,
    ResponseTooLargeError,
    TransientIntegrationError,
)


class JsonHttpClient:
    """Calls a chat app's web API and sorts failures into "try again" (429, 5xx, network) and "give up".

    Addresses never appear in its errors or logs, because Telegram's hold the bot token.
    """

    def __init__(
        self,
        service: str,
        headers: Mapping[str, str] | None = None,
        opener: OpenerDirector | None = None,
    ) -> None:
        self._service = service
        self._headers = dict(headers or {})
        self._opener = opener or build_opener()

    @RetryOnTransient()
    def post_json(self, url: str, body: Mapping[str, Any]) -> dict[str, Any]:
        """POST `body` as JSON to `url` and return the JSON answer."""
        request = Request(
            url,
            data=json.dumps(body, ensure_ascii=False).encode(Encoding.UTF8),
            method=HttpMethod.POST,
            headers={**self._headers, HttpHeader.CONTENT_TYPE: ContentType.JSON},
        )
        return self._json(self._send(request, Limit.MAX_JSON_BYTES))

    @RetryOnTransient()
    def get_json(self, url: str) -> dict[str, Any]:
        """GET `url` and return the JSON answer."""
        return self._json(self._send(self._get(url), Limit.MAX_JSON_BYTES))

    @RetryOnTransient()
    def get_audio(self, url: str, stated_size: object) -> bytes:
        """Download a voice note; raise AudioTooLongError when its stated or real size is over the cap."""
        if urlparse(url).scheme != UrlScheme.HTTPS:
            raise PermanentIntegrationError(ErrorMessage.MEDIA_URL_INVALID)
        if isinstance(stated_size, int) and stated_size > Limit.MAX_AUDIO_BYTES:
            raise AudioTooLongError(ErrorMessage.AUDIO_TOO_LONG.format(Limit.MAX_AUDIO_BYTES))
        try:
            return self._send(self._get(url), Limit.MAX_AUDIO_BYTES)
        except ResponseTooLargeError as error:
            raise AudioTooLongError(ErrorMessage.AUDIO_TOO_LONG.format(Limit.MAX_AUDIO_BYTES)) from error

    def _get(self, url: str) -> Request:
        return Request(url, method=HttpMethod.GET, headers=self._headers)

    def _send(self, request: Request, max_bytes: int) -> bytes:
        try:
            with self._opener.open(request, timeout=Limit.HTTP_TIMEOUT_SECONDS) as response:
                data = response.read(max_bytes + 1)
        except HTTPError as error:
            raise self._http_error(error) from error
        except (URLError, TimeoutError, ConnectionError) as error:
            raise TransientIntegrationError(ErrorMessage.SERVICE_UNREACHABLE.format(self._service, error)) from error
        if len(data) > max_bytes:
            raise ResponseTooLargeError(ErrorMessage.RESPONSE_TOO_LARGE.format(max_bytes))
        return data

    def _http_error(self, error: HTTPError) -> AgentError:
        detail = error.read(Limit.ERROR_BODY_CHARS).decode(Encoding.UTF8, errors=Encoding.ERRORS_REPLACE)
        message = ErrorMessage.SERVICE_HTTP_ERROR.format(self._service, error.code, detail)
        retryable = error.code in HttpStatus.RETRYABLE_CLIENT_ERRORS or error.code >= HttpStatus.SERVER_ERROR_FLOOR
        return TransientIntegrationError(message) if retryable else PermanentIntegrationError(message)

    def _json(self, data: bytes) -> dict[str, Any]:
        try:
            parsed = json.loads(data.decode(Encoding.UTF8)) if data else {}
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise PermanentIntegrationError(ErrorMessage.SERVICE_BAD_JSON.format(self._service)) from error
        if not isinstance(parsed, dict):
            raise PermanentIntegrationError(ErrorMessage.SERVICE_BAD_JSON.format(self._service))
        return parsed
