"""Rules for the agent's memory of the events it added or changed for you."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta

from agent.constants.gemini import MemoryPromptText
from agent.constants.limits import Limit
from agent.domain.models import MemoryEntry


class MemoryPolicy:
    """Keeps the events the agent added or changed, newest touch first, and names them E1, E2... for the model.

    E1 is always the event the agent most recently added or changed, so "the last meeting"
    or "it" can be found. Entries older than 30 days are dropped, and at most 20 are kept.
    """

    def __init__(self, max_entries: int = Limit.MEMORY_ENTRIES, max_age: timedelta | None = None) -> None:
        self._max_entries = max_entries
        self._max_age = max_age or timedelta(days=Limit.MEMORY_DAYS)

    def ordered(self, memory: Iterable[MemoryEntry]) -> tuple[MemoryEntry, ...]:
        """Return the entries, the most recently touched first."""
        return tuple(sorted(memory, key=lambda entry: entry.touched_at, reverse=True))

    def labelled(self, memory: Iterable[MemoryEntry]) -> list[tuple[str, MemoryEntry]]:
        """Return (label, entry) pairs: E1 for the most recently touched, then E2 and on."""
        return [
            (MemoryPromptText.LABEL.format(position), entry)
            for position, entry in enumerate(self.ordered(memory), start=1)
        ]

    def find(self, memory: Iterable[MemoryEntry], label: str | None) -> MemoryEntry | None:
        """Return the entry with `label` (E1, e1...), or None."""
        if not label:
            return None
        wanted = label.strip().upper()
        return next((entry for name, entry in self.labelled(memory) if name == wanted), None)

    def remember(
        self, memory: Sequence[MemoryEntry], entries: Sequence[MemoryEntry], now: datetime
    ) -> tuple[MemoryEntry, ...]:
        """Return the memory with `entries` added or replaced (by event id), old ones dropped and the size capped."""
        by_id = {entry.event_id: entry for entry in memory}
        by_id.update((entry.event_id, entry) for entry in entries)
        oldest = now - self._max_age
        kept = (entry for entry in by_id.values() if entry.touched_at >= oldest)
        return self.ordered(kept)[: self._max_entries]

    def forget(self, memory: Sequence[MemoryEntry], event_ids: Iterable[str]) -> tuple[MemoryEntry, ...]:
        """Return the memory without the events in `event_ids` (removed or no longer in the calendar)."""
        gone = set(event_ids)
        return self.ordered(entry for entry in memory if entry.event_id not in gone)
