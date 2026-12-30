"""Ports: reading a chat app's webhook calls."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping

from agent.domain.models import WebhookBatch


class WebhookParser(ABC):
    """Turns a webhook body into the messages it carries."""

    @abstractmethod
    def parse(self, body: bytes) -> WebhookBatch:
        """Return the messages and the count of status updates in `body`."""


class SubscriptionCheck(ABC):
    """Answers the provider's one-time webhook subscription check."""

    @abstractmethod
    def answer(self, query: Mapping[str, str]) -> str:
        """Return the challenge to echo, or raise WebhookRejected."""
