"""Builds the calendar event to write for one action item."""

from __future__ import annotations

from datetime import datetime

from agent.constants.app import Separator
from agent.constants.calendar import EventText
from agent.domain.colour_policy import ColourPolicy
from agent.domain.event_identity import EventIdentity
from agent.domain.models import ActionItem, EventDraft, InboundMessage
from agent.domain.scheduling import EventTimePolicy


class EventDraftBuilder:
    """Turns a checked action item into the exact event to write: time, colour, title, notes and a fixed id."""

    def __init__(
        self,
        timing: EventTimePolicy,
        colours: ColourPolicy,
        identity: EventIdentity,
        time_zone: str,
    ) -> None:
        self._timing = timing
        self._colours = colours
        self._identity = identity
        self._time_zone = time_zone

    def build(
        self,
        item: ActionItem,
        message: InboundMessage,
        index: int,
        now: datetime,
        transcript: str | None,
    ) -> EventDraft:
        """Return the draft for item number `index` of `message`."""
        timing = self._timing.timing_for(item, now)
        lines = [EventText.SOURCE_LINE]
        if item.notes:
            lines.append(item.notes)
        if timing.needs_date:
            lines.append(EventText.NEEDS_DATE_LINE)
        elif self._colours.needs_review(item, timing):
            lines.append(EventText.REVIEW_LINE)
        if transcript:
            lines.append(EventText.VOICE_NOTE_LINE.format(transcript))
        return EventDraft(
            event_id=self._identity.event_id(message.message_id, index),
            summary=self._colours.title_for(item),
            description=Separator.BLANK_LINE.join(lines),
            location=item.location,
            colour_id=self._colours.colour_for(item, timing),
            timing=timing,
            time_zone=self._time_zone,
            source_message_id=message.message_id,
        )
