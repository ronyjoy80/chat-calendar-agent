"""Reads events from a Google Calendar events.list answer, for the clash check."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from agent.constants.calendar import CalendarField, CalendarValue, EventText
from agent.domain.models import CalendarEntry, EventTiming


class CalendarEntryReader:
    """Turns listed events into CalendarEntries, leaving out those that do not take up your time.

    Left out: all-day events, cancelled events, events marked "free", and events you
    declined. Times are shown in your time zone.
    """

    def __init__(self, zone: ZoneInfo) -> None:
        self._zone = zone

    def read(self, items: Any) -> tuple[CalendarEntry, ...]:
        """Return the busy, timed events in `items` (the answer's `items` list)."""
        if not isinstance(items, list):
            return ()
        entries = (self._entry(item) for item in items if isinstance(item, Mapping))
        return tuple(entry for entry in entries if entry is not None)

    def _entry(self, item: Mapping[str, Any]) -> CalendarEntry | None:
        if item.get(CalendarField.STATUS) == CalendarValue.CANCELLED:
            return None
        if item.get(CalendarField.TRANSPARENCY) == CalendarValue.TRANSPARENT or self._declined(item):
            return None
        start = self._moment(item.get(CalendarField.START))
        end = self._moment(item.get(CalendarField.END))
        event_id = item.get(CalendarField.ID)
        if start is None or end is None or not isinstance(event_id, str):
            return None
        title = item.get(CalendarField.SUMMARY)
        return CalendarEntry(
            event_id=event_id,
            title=title if isinstance(title, str) and title.strip() else EventText.NO_TITLE,
            timing=EventTiming(start=start, end=end, day=None, needs_date=False),
        )

    def _declined(self, item: Mapping[str, Any]) -> bool:
        attendees = item.get(CalendarField.ATTENDEES)
        if not isinstance(attendees, list):
            return False
        return any(
            isinstance(attendee, Mapping)
            and attendee.get(CalendarField.SELF) is True
            and attendee.get(CalendarField.RESPONSE_STATUS) == CalendarValue.DECLINED
            for attendee in attendees
        )

    def _moment(self, value: Any) -> datetime | None:
        # All-day events carry only a date, so they have no dateTime and are left out.
        if not isinstance(value, Mapping) or not isinstance(value.get(CalendarField.DATE_TIME), str):
            return None
        try:
            moment = datetime.fromisoformat(value[CalendarField.DATE_TIME])
        except ValueError:
            return None
        return moment.astimezone(self._zone) if moment.tzinfo is not None else moment.replace(tzinfo=self._zone)
