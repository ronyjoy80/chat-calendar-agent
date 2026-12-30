"""Rules for where an action item goes in time."""

from __future__ import annotations

from datetime import datetime, timedelta

from agent.constants.limits import Limit
from agent.domain.models import ActionItem, EventTiming


class EventTimePolicy:
    """Decides when an action item sits in the calendar: at its time, all day on its date, or all day today marked "needs a date".

    A timed item without a valid end gets the default length (30 minutes).
    """

    def __init__(self, default_length: timedelta | None = None) -> None:
        self._default_length = default_length or timedelta(minutes=Limit.DEFAULT_EVENT_MINUTES)

    def timing_for(self, item: ActionItem, now: datetime) -> EventTiming:
        """Return the timing for `item`, using `now` (zone-aware) when no date was given."""
        if item.start is not None:
            end = item.end if item.end is not None and item.end > item.start else None
            return EventTiming(
                start=item.start,
                end=end or item.start + self._default_length,
                day=None,
                needs_date=False,
            )
        if item.day is not None:
            return EventTiming(start=None, end=None, day=item.day, needs_date=False)
        return EventTiming(start=None, end=None, day=now.date(), needs_date=True)
