"""Port: the agent's memory of messages it has taken in."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from agent.constants.categories import LedgerStatus
from agent.domain.models import InboundMessage, LedgerRecord


class MessageLedger(ABC):
    """Remembers each message: to skip Meta's repeat deliveries, and to know which events a message made (for Undo)."""

    @abstractmethod
    def claim(self, message: InboundMessage) -> bool:
        """Record a new message; return False when it was already recorded (a repeat delivery)."""

    @abstractmethod
    def release(self, message_id: str) -> None:
        """Forget a claim, so a later delivery of the same message is taken in again."""

    @abstractmethod
    def record_events(self, message_id: str, event_ids: Sequence[str]) -> None:
        """Remember which events a message created."""

    @abstractmethod
    def mark(self, message_id: str, status: LedgerStatus) -> None:
        """Set where a message stands."""

    @abstractmethod
    def record(self, message_id: str) -> LedgerRecord | None:
        """Return what is remembered about a message, or None."""
