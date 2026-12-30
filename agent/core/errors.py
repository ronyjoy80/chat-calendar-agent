"""The agent's exception tree: one root, split by what the caller should do next (reject, retry or give up)."""

from __future__ import annotations

from agent.constants.http import HttpStatus


class AgentError(Exception):
    """Root of every failure the agent raises on purpose."""


class ConfigurationError(AgentError):
    """A setting is missing or wrong; the instance cannot do its job until the deployment is fixed."""


class RegistryError(AgentError):
    """A registry was asked for a key nobody registered, or a class was registered wrongly."""


class WebhookRejected(AgentError):
    """A webhook call that must be refused (bad signature, wrong verify token, unreadable body)."""

    def __init__(self, reason: str, status: int = HttpStatus.FORBIDDEN) -> None:
        super().__init__(reason)
        self.status = status


class TransientIntegrationError(AgentError):
    """A chat app or Google failed for a passing reason (rate limit, 5xx, timeout); trying again may work."""


class PermanentIntegrationError(AgentError):
    """A chat app or Google refused for a reason that a retry will not change."""


class ResponseTooLargeError(PermanentIntegrationError):
    """A download was bigger than the cap set for it."""


class AudioTooLongError(PermanentIntegrationError):
    """A voice note is over the size the agent accepts (about five minutes)."""


class ExtractionError(PermanentIntegrationError):
    """The model's answer could not be read as action items."""


class EventGoneError(PermanentIntegrationError):
    """An event the agent was asked to change is no longer in the calendar (removed by hand)."""
