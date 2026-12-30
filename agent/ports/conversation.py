"""Port: the agent's memory of its conversation with each sender."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from agent.domain.models import ConversationState, MemoryEntry, Scratchpad


class ConversationStore(ABC):
    """Keeps, per sender, the events the agent added or changed (memory) and the one change or question waiting for an answer (scratchpad)."""

    @abstractmethod
    def load(self, sender: str) -> ConversationState:
        """Return what is kept for `sender`; an empty state when nothing is."""

    @abstractmethod
    def save_memory(self, sender: str, memory: Sequence[MemoryEntry]) -> None:
        """Replace the remembered events of `sender`."""

    @abstractmethod
    def hold(self, sender: str, scratchpad: Scratchpad) -> None:
        """Make `scratchpad` the one thing waiting for an answer from `sender`, replacing any earlier one."""

    @abstractmethod
    def drop(self, sender: str, message_id: str) -> None:
        """Stop waiting, but only when what waits is the one made for `message_id` (a newer one is kept)."""
