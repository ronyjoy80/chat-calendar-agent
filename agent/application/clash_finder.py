"""Finds what is already in your calendar at the time of a new or moved event."""

from __future__ import annotations

from collections.abc import Sequence

from agent.constants.categories import ChangeKind
from agent.constants.limits import Limit
from agent.domain.models import CalendarEntry, EventTiming, ProposedChange
from agent.ports.calendar import CalendarGateway


class ClashFinder:
    """Looks up the events that overlap each new or moved timed event, so the proposal can warn you before you say Yes.

    The events being proposed are not clashes with themselves; at most 3 clashes are listed.
    All-day events are not checked: they do not block a time.
    """

    def __init__(self, calendar: CalendarGateway, limit: int = Limit.MAX_CLASHES) -> None:
        self._calendar = calendar
        self._limit = limit

    def find(self, changes: Sequence[ProposedChange]) -> tuple[CalendarEntry, ...]:
        """Return the events that overlap the new times in `changes`."""
        own_ids = {self._event_id(change) for change in changes}
        found: dict[str, CalendarEntry] = {}
        for change in changes:
            timing = self._new_timing(change)
            if timing is None or timing.start is None or timing.end is None:
                continue
            for entry in self._calendar.overlapping(timing.start, timing.end):
                if entry.event_id not in own_ids:
                    found.setdefault(entry.event_id, entry)
        return tuple(found.values())[: self._limit]

    def _new_timing(self, change: ProposedChange) -> EventTiming | None:
        if change.kind is ChangeKind.CREATE and change.draft is not None:
            return change.draft.timing
        if change.kind is ChangeKind.UPDATE and change.patch is not None:
            return change.patch.timing
        return None

    def _event_id(self, change: ProposedChange) -> str | None:
        if change.draft is not None:
            return change.draft.event_id
        return change.target.event_id if change.target is not None else None
