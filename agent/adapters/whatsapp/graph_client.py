"""HTTPS client for Meta's Graph API, built on the standard library."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import OpenerDirector, Request, build_opener

from agent.constants.app import Encoding
from agent.constants.errors import ErrorMessage
from agent.constants.http import AuthScheme, ContentType, HttpHeader, HttpMethod, HttpStatus, UrlScheme
from agent.constants.limits import Limit
from agent.constants.whatsapp import GraphApi
from agent.core.config import WhatsAppApiSettings
from agent.core.decorators import RetryOnTransient
from agent.core.errors import (
    AgentError,
    PermanentIntegrationError,
    ResponseTooLargeError,
    TransientIntegrationError,
)


class GraphHttpClient:
    """Makes authorised calls to Meta's Graph API and sorts failures into "try again" (429, 5xx, network) and "give up"."""

    def __init__(
        self,
        settings: WhatsAppApiSettings,
        opener: OpenerDirector | None = None,
        timeout: float = Limit.HTTP_TIMEOUT_SECONDS,
    ) -> None:
        self._settings = settings
        self._opener = opener or build_opener()
        self._timeout = timeout

    def url_for(self, path: str) -> str:
        """Return the full Graph API address of `path`."""
        return GraphApi.BASE_URL.format(version=self._settings.graph_version, path=path)

    @RetryOnTransient()
    def post_json(self, path: str, body: Mapping[str, Any]) -> dict[str, Any]:
        """POST `body` as JSON to `path` and return the JSON answer."""
        request = Request(
            self.url_for(path),
            data=json.dumps(body, ensure_ascii=False).encode(Encoding.UTF8),
            method=HttpMethod.POST,
            headers=self._headers(ContentType.JSON),
        )
        return self._json(self._send(request, Limit.MAX_JSON_BYTES))

    @RetryOnTransient()
    def get_json(self, path: str) -> dict[str, Any]:
        """GET `path` and return the JSON answer."""
        request = Request(self.url_for(path), method=HttpMethod.GET, headers=self._headers())
        return self._json(self._send(request, Limit.MAX_JSON_BYTES))

    @RetryOnTransient()
    def get_bytes(self, url: str, max_bytes: int) -> bytes:
        """Download `url` (a media address Meta handed out) up to `max_bytes`."""
        if urlparse(url).scheme != UrlScheme.HTTPS:
            raise PermanentIntegrationError(ErrorMessage.MEDIA_URL_INVALID)
        request = Request(url, method=HttpMethod.GET, headers=self._headers())
        return self._send(request, max_bytes)

    def _headers(self, content_type: str | None = None) -> dict[str, str]:
        headers = {HttpHeader.AUTHORIZATION: AuthScheme.BEARER.format(self._settings.access_token)}
        if content_type is not None:
            headers[HttpHeader.CONTENT_TYPE] = content_type
        return headers

    def _send(self, request: Request, max_bytes: int) -> bytes:
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                data = response.read(max_bytes + 1)
        except HTTPError as error:
            raise self._http_error(error) from error
        except (URLError, TimeoutError, ConnectionError) as error:
            raise TransientIntegrationError(ErrorMessage.GRAPH_UNREACHABLE.format(error)) from error
        if len(data) > max_bytes:
            raise ResponseTooLargeError(ErrorMessage.RESPONSE_TOO_LARGE.format(max_bytes))
        return data

    def _http_error(self, error: HTTPError) -> AgentError:
        detail = error.read(Limit.ERROR_BODY_CHARS).decode(Encoding.UTF8, errors=Encoding.ERRORS_REPLACE)
        message = ErrorMessage.GRAPH_HTTP_ERROR.format(error.code, detail)
        retryable = error.code in HttpStatus.RETRYABLE_CLIENT_ERRORS or error.code >= HttpStatus.SERVER_ERROR_FLOOR
        return TransientIntegrationError(message) if retryable else PermanentIntegrationError(message)

    def _json(self, data: bytes) -> dict[str, Any]:
        try:
            parsed = json.loads(data.decode(Encoding.UTF8)) if data else {}
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise PermanentIntegrationError(ErrorMessage.GRAPH_BAD_JSON) from error
        if not isinstance(parsed, dict):
            raise PermanentIntegrationError(ErrorMessage.GRAPH_BAD_JSON)
        return parsed
