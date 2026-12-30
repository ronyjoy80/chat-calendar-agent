"""Framework-free views of an HTTP request and reply."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from agent.constants.http import ContentType, HttpHeader


@dataclass(frozen=True, slots=True)
class InboundHttpRequest:
    """The parts of an HTTP request the agent reads, copied out of the web framework's own object."""

    method: str
    body: bytes
    headers: Mapping[str, str] = field(default_factory=dict)
    query: Mapping[str, str] = field(default_factory=dict)

    def header(self, name: str) -> str | None:
        """Return a header by case-insensitive name, or None."""
        return self.headers.get(name.lower())


@dataclass(frozen=True, slots=True)
class HttpReply:
    """What an endpoint answers: a short plain-text body and a status code."""

    body: str
    status: int

    def as_response(self) -> tuple[str, int, dict[str, str]]:
        """Return the (body, status, headers) tuple functions-framework sends back."""
        return self.body, self.status, {HttpHeader.CONTENT_TYPE: ContentType.TEXT}


class FrameworkRequestReader:
    """Copies a functions-framework (Flask) request into an InboundHttpRequest, so nothing else depends on Flask."""

    def read(self, request: Any) -> InboundHttpRequest:
        """Return the framework-free view of `request` (the raw body is kept for the signature check)."""
        return InboundHttpRequest(
            method=str(request.method).upper(),
            body=request.get_data(cache=True),
            headers={str(name).lower(): str(value) for name, value in request.headers.items()},
            query={str(name): str(value) for name, value in request.args.items()},
        )
