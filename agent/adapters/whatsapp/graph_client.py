"""Client for Meta's Graph API."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.request import OpenerDirector

from agent.adapters.http.json_client import JsonHttpClient
from agent.constants.http import AuthScheme, HttpHeader, ServiceName
from agent.constants.whatsapp import GraphApi
from agent.core.config import WhatsAppApiSettings


class GraphHttpClient:
    """Makes calls to Meta's Graph API, authorised with the bot's access token."""

    def __init__(self, settings: WhatsAppApiSettings, opener: OpenerDirector | None = None) -> None:
        self._version = settings.graph_version
        headers = {HttpHeader.AUTHORIZATION: AuthScheme.BEARER.format(settings.access_token)}
        self._http = JsonHttpClient(ServiceName.WHATSAPP, headers, opener)

    def url_for(self, path: str) -> str:
        """Return the full Graph API address of `path`."""
        return GraphApi.BASE_URL.format(version=self._version, path=path)

    def post_json(self, path: str, body: Mapping[str, Any]) -> dict[str, Any]:
        """POST `body` as JSON to `path` and return the JSON answer."""
        return self._http.post_json(self.url_for(path), body)

    def get_json(self, path: str) -> dict[str, Any]:
        """GET `path` and return the JSON answer."""
        return self._http.get_json(self.url_for(path))

    def get_audio(self, url: str, stated_size: object) -> bytes:
        """Download a voice note from `url` (a media address Meta handed out)."""
        return self._http.get_audio(url, stated_size)
