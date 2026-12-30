"""Loads webhook fixtures and builds the HTTP requests Meta and Cloud Tasks would send."""

from __future__ import annotations

from collections.abc import Mapping

from agent.adapters.whatsapp.webhook_security import WebhookSignature
from agent.constants.http import HttpHeader, HttpMethod
from agent.interface.http_messages import InboundHttpRequest
from tests.constants.paths import SuitePath
from tests.constants.values import SampleValue
from tests.support.paths import ProjectPaths


class FixtureLoader:
    """Reads a webhook payload saved under tests/fixtures."""

    def load(self, name: str) -> bytes:
        """Return the raw bytes of fixture `name` (without the .json suffix)."""
        return (ProjectPaths.FIXTURES / (name + SuitePath.JSON_SUFFIX)).read_bytes()


class RequestFactory:
    """Builds framework-free requests: Meta's signed webhook POSTs, its GET check, and Cloud Tasks calls."""

    def __init__(self, app_secret: str = SampleValue.APP_SECRET) -> None:
        self._signature = WebhookSignature(app_secret)

    def signed_post(self, body: bytes) -> InboundHttpRequest:
        """A POST signed the way Meta signs it."""
        return self.post(body, {HttpHeader.HUB_SIGNATURE: self._signature.expected(body)})

    def post(self, body: bytes, headers: Mapping[str, str] | None = None) -> InboundHttpRequest:
        """A POST with the given headers (names are lower-cased like the framework reader does)."""
        lowered = {name.lower(): value for name, value in (headers or {}).items()}
        return InboundHttpRequest(method=HttpMethod.POST, body=body, headers=lowered)

    def get(self, query: Mapping[str, str]) -> InboundHttpRequest:
        """A GET with the given query parameters."""
        return InboundHttpRequest(method=HttpMethod.GET, body=bytes(), query=dict(query))

    def task(self, body: bytes, retry_count: int | None = None) -> InboundHttpRequest:
        """A Cloud Tasks call, optionally carrying the retry-count header."""
        headers = {} if retry_count is None else {HttpHeader.TASK_RETRY_COUNT: str(retry_count)}
        return self.post(body, headers)
