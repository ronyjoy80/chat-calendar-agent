"""Class-based decorators shared by the agent: signature guard, retry on passing errors, and step timing logs."""

from __future__ import annotations

import functools
import logging
import time
from collections.abc import Callable
from typing import Any, Protocol

from agent.constants.limits import Limit
from agent.constants.logs import LogField, LogMessage
from agent.core.errors import TransientIntegrationError

LOGGER = logging.getLogger(__name__)


class SignatureCheck(Protocol):
    """Anything that can confirm a webhook call came from the chat app; `header` names the HTTP header that proves it."""

    header: str

    def verify(self, body: bytes, signature_header: str | None) -> None:
        """Raise WebhookRejected when the signature is missing or wrong."""


class SignedRequest(Protocol):
    """The parts of an HTTP request a signature check needs."""

    body: bytes

    def header(self, name: str) -> str | None:
        """Return a header value by case-insensitive name, or None."""


class SignatureGuarded(Protocol):
    """An object whose methods may be guarded by RequireSignature."""

    signature_check: SignatureCheck


class RequireSignature:
    """Lets a webhook call through only when its proof header is right, so only the chat app can add events to your calendar.

    The decorated method must take `(self, request)`; `self.signature_check` does the check.
    """

    def __call__(self, method: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(method)
        def guarded(owner: SignatureGuarded, request: SignedRequest, *args: Any, **kwargs: Any) -> Any:
            check = owner.signature_check
            check.verify(request.body, request.header(check.header))
            return method(owner, request, *args, **kwargs)

        return guarded


class RetryOnTransient:
    """Retries a call to a chat app or Google that failed for a passing reason, so a short outage does not lose your message.

    Waits grow as base_delay * 2^(attempt-1), capped at max_delay. Only
    TransientIntegrationError is retried; every other error passes straight through.
    """

    def __init__(
        self,
        attempts: int = Limit.RETRY_ATTEMPTS,
        base_delay: float = Limit.RETRY_BASE_DELAY_SECONDS,
        max_delay: float = Limit.RETRY_MAX_DELAY_SECONDS,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        self._attempts = max(1, attempts)
        self._base_delay = base_delay
        self._max_delay = max_delay
        self._sleeper = sleeper

    def delay_for(self, attempt: int) -> float:
        """Return how long to wait after failed attempt number `attempt` (1-based)."""
        return min(self._base_delay * (2 ** (attempt - 1)), self._max_delay)

    def __call__(self, func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def retrying(*args: Any, **kwargs: Any) -> Any:
            attempt = 1
            while True:
                try:
                    return func(*args, **kwargs)
                except TransientIntegrationError as error:
                    if attempt >= self._attempts:
                        raise
                    delay = self.delay_for(attempt)
                    LOGGER.warning(
                        LogMessage.RETRYING, func.__qualname__, attempt, self._attempts, delay, error
                    )
                    # Resolved at call time so tests can replace time.sleep.
                    sleeper = self._sleeper if self._sleeper is not None else time.sleep
                    sleeper(delay)
                    attempt += 1

        return retrying


class LogStage:
    """Logs how long one step of handling a message took (or how it failed), so one message can be followed in Cloud Logging."""

    def __init__(self, stage: str) -> None:
        self._stage = stage

    def __call__(self, func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def timed(*args: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            try:
                result = func(*args, **kwargs)
            except Exception as error:
                # Logged and re-raised unchanged; the caller decides what the failure means.
                elapsed = self._elapsed_ms(started)
                LOGGER.warning(
                    LogMessage.STAGE_FAILED, self._stage, elapsed, error, extra=self._extra(elapsed)
                )
                raise
            elapsed = self._elapsed_ms(started)
            LOGGER.info(LogMessage.STAGE_DONE, self._stage, elapsed, extra=self._extra(elapsed))
            return result

        return timed

    def _elapsed_ms(self, started: float) -> float:
        return (time.perf_counter() - started) * Limit.MILLISECONDS_PER_SECOND

    def _extra(self, elapsed_ms: float) -> dict[str, Any]:
        return {LogField.STAGE: self._stage, LogField.DURATION_MS: round(elapsed_ms)}
