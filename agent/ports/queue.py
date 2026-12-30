"""Port: the hand-over from the webhook to the worker."""

from __future__ import annotations

from abc import ABC, abstractmethod

from agent.domain.models import InboundMessage


class WorkQueue(ABC):
    """Queues a message for the worker, so the chat app gets its answer at once and slow work can retry safely."""

    @abstractmethod
    def enqueue(self, message: InboundMessage) -> None:
        """Queue `message` for processing."""
