"""Port: where action items end up."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from agent.domain.models import CalendarEntry, CreatedEvent, EventDraft, EventPatch


class CalendarGateway(ABC):
    """Adds, changes, removes and looks up events in your calendar."""

    @abstractmethod
    def insert(self, draft: EventDraft) -> CreatedEvent:
        """Add the event; adding an id that already exists counts as done (a retried message)."""

    @abstractmethod
    def update(self, event_id: str, patch: EventPatch, time_zone: str) -> None:
        """Change the given fields of an event; raise EventGoneError when it is no longer there."""

    @abstractmethod
    def delete(self, event_id: str) -> None:
        """Remove the event; an event that is already gone counts as done."""

    @abstractmethod
    def overlapping(self, start: datetime, end: datetime) -> tuple[CalendarEntry, ...]:
        """Return the timed events that take up some of the time from `start` to `end` (free, declined and all-day ones left out)."""
