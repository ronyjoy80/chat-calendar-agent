"""Sorts Google Cloud client-library errors into the agent's retry / give-up errors."""

from __future__ import annotations

from google.api_core import exceptions as google_exceptions

from agent.constants.errors import ErrorMessage
from agent.core.errors import AgentError, PermanentIntegrationError, TransientIntegrationError


class GoogleApiErrorMapper:
    """Turns a Firestore or Cloud Tasks failure into "try again" (unavailable, timeout, rate limit, aborted) or "give up"."""

    TRANSIENT = (
        google_exceptions.ServiceUnavailable,
        google_exceptions.DeadlineExceeded,
        google_exceptions.TooManyRequests,
        google_exceptions.InternalServerError,
        google_exceptions.GatewayTimeout,
        google_exceptions.Aborted,
        google_exceptions.ResourceExhausted,
    )

    def map(self, error: google_exceptions.GoogleAPIError) -> AgentError:
        """Return the agent error that matches `error`."""
        message = ErrorMessage.GOOGLE_CLOUD_ERROR.format(error)
        if isinstance(error, (*self.TRANSIENT, google_exceptions.RetryError)):
            return TransientIntegrationError(message)
        return PermanentIntegrationError(message)
