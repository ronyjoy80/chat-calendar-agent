"""The Google Calendar API's JSON shape for one event, and for a change to one."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from agent.constants.calendar import CalendarField, CalendarValue
from agent.constants.limits import Limit
from agent.domain.models import EventDraft, EventPatch, EventTiming


class CalendarEventBody:
    """Writes an EventDraft (or an EventPatch) as the JSON body Google Calendar expects, tagged so the agent's events can be told apart.

    All-day events end on the next day, because Google treats the end date as exclusive.
    """

    def build(self, draft: EventDraft) -> dict[str, Any]:
        """Return the events.insert body for `draft`."""
        body: dict[str, Any] = {
            CalendarField.ID: draft.event_id,
            CalendarField.SUMMARY: draft.summary,
            CalendarField.DESCRIPTION: draft.description,
            CalendarField.COLOR_ID: draft.colour_id,
            CalendarField.START: self.start(draft.timing, draft.time_zone),
            CalendarField.END: self.end(draft.timing, draft.time_zone),
            CalendarField.EXTENDED_PROPERTIES: {
                CalendarField.PRIVATE: {
                    CalendarField.SOURCE: CalendarValue.SOURCE_AGENT,
                    CalendarField.SOURCE_MESSAGE: draft.source_message_id,
                }
            },
        }
        if draft.location:
            body[CalendarField.LOCATION] = draft.location
        return body

    def patch(self, patch: EventPatch, time_zone: str) -> dict[str, Any]:
        """Return the events.patch body: only the fields that change."""
        body: dict[str, Any] = {}
        if patch.title is not None:
            body[CalendarField.SUMMARY] = patch.title
        if patch.colour_id is not None:
            body[CalendarField.COLOR_ID] = patch.colour_id
        if patch.timing is not None:
            # The other kind of time is set to null, so moving a timed event to a whole day (or
            # back) clears the old value; in a patch, null removes a field.
            cleared = CalendarField.DATE_TIME if patch.timing.all_day else CalendarField.DATE
            body[CalendarField.START] = {**self.start(patch.timing, time_zone), cleared: None}
            body[CalendarField.END] = {**self.end(patch.timing, time_zone), cleared: None}
        return body

    def start(self, timing: EventTiming, time_zone: str) -> dict[str, str]:
        """The start of an event: a date for all-day events, a date-time otherwise."""
        if timing.day is not None:
            return {CalendarField.DATE: timing.day.isoformat()}
        return self._moment(timing.start, time_zone)

    def end(self, timing: EventTiming, time_zone: str) -> dict[str, str]:
        """The end of an event: the next day for all-day events, a date-time otherwise."""
        if timing.day is not None:
            next_day = timing.day + timedelta(days=Limit.ALL_DAY_SPAN_DAYS)
            return {CalendarField.DATE: next_day.isoformat()}
        return self._moment(timing.end, time_zone)

    def _moment(self, moment: datetime | None, time_zone: str) -> dict[str, str]:
        if moment is None:
            return {CalendarField.TIME_ZONE: time_zone}
        return {CalendarField.DATE_TIME: moment.isoformat(), CalendarField.TIME_ZONE: time_zone}
