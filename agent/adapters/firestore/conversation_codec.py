"""The Firestore shape of the agent's memory and scratchpad."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any

from agent.constants.app import Separator
from agent.constants.categories import ChangeKind
from agent.constants.storage import ConversationField as Field
from agent.domain.models import (
    ConversationState,
    EventDraft,
    EventPatch,
    EventTiming,
    MemoryEntry,
    ProposedChange,
    Scratchpad,
)


class ConversationCodec:
    """Writes memory and the scratchpad as plain Firestore maps and reads them back; anything unreadable is left out.

    Times are kept as ISO text with their offset, so they come back in the same zone. A
    waiting change keeps the exact event it would write, so Yes writes what you saw.
    """

    def state(self, data: Mapping[str, Any]) -> ConversationState:
        """Read a whole conversation document."""
        memory = tuple(
            entry for entry in (self.read_entry(raw) for raw in self._list(data.get(Field.MEMORY))) if entry is not None
        )
        return ConversationState(memory=memory, scratchpad=self.read_scratchpad(data.get(Field.PENDING)))

    def write_memory(self, memory: Sequence[MemoryEntry]) -> list[dict[str, Any]]:
        """The memory as a list of maps."""
        return [self.write_entry(entry) for entry in memory]

    def write_entry(self, entry: MemoryEntry) -> dict[str, Any]:
        """One remembered event."""
        return {
            Field.EVENT_ID: entry.event_id,
            Field.TITLE: entry.title,
            Field.COLOUR_ID: entry.colour_id,
            Field.TIMING: self.write_timing(entry.timing),
            Field.TOUCHED_AT: entry.touched_at.isoformat(),
        }

    def read_entry(self, raw: Any) -> MemoryEntry | None:
        """One remembered event, or None when it cannot be read."""
        if not isinstance(raw, Mapping):
            return None
        timing = self.read_timing(raw.get(Field.TIMING))
        touched_at = self._moment(raw.get(Field.TOUCHED_AT))
        event_id, title = raw.get(Field.EVENT_ID), raw.get(Field.TITLE)
        if timing is None or touched_at is None or not isinstance(event_id, str) or not isinstance(title, str):
            return None
        colour_id = raw.get(Field.COLOUR_ID)
        return MemoryEntry(event_id, title, timing, str(colour_id or Separator.EMPTY), touched_at)

    def write_scratchpad(self, scratchpad: Scratchpad) -> dict[str, Any]:
        """The change or question waiting for an answer."""
        return {
            Field.MESSAGE_ID: scratchpad.message_id,
            Field.EXPIRES_AT: scratchpad.expires_at.isoformat(),
            Field.CHANGES: [self.write_change(change) for change in scratchpad.changes],
            Field.QUESTION: scratchpad.question,
            Field.OPTIONS: list(scratchpad.options),
        }

    def read_scratchpad(self, raw: Any) -> Scratchpad | None:
        """The waiting change or question, or None when there is none or it cannot be read."""
        if not isinstance(raw, Mapping):
            return None
        message_id = raw.get(Field.MESSAGE_ID)
        expires_at = self._moment(raw.get(Field.EXPIRES_AT))
        if not isinstance(message_id, str) or expires_at is None:
            return None
        changes = tuple(
            change for change in (self.read_change(item) for item in self._list(raw.get(Field.CHANGES))) if change is not None
        )
        question = raw.get(Field.QUESTION)
        options = tuple(str(option) for option in self._list(raw.get(Field.OPTIONS)) if isinstance(option, str))
        if not isinstance(question, str) and not changes:
            return None
        return Scratchpad(
            message_id=message_id,
            expires_at=expires_at,
            changes=changes,
            question=question if isinstance(question, str) else None,
            options=options,
        )

    def write_change(self, change: ProposedChange) -> dict[str, Any]:
        """One proposed change."""
        return {
            Field.KIND: change.kind.value,
            Field.DRAFT: self.write_draft(change.draft) if change.draft is not None else None,
            Field.TARGET: self.write_entry(change.target) if change.target is not None else None,
            Field.PATCH: self.write_patch(change.patch) if change.patch is not None else None,
        }

    def read_change(self, raw: Any) -> ProposedChange | None:
        """One proposed change, or None when it cannot be read or is incomplete."""
        if not isinstance(raw, Mapping):
            return None
        try:
            kind = ChangeKind(raw.get(Field.KIND))
        except ValueError:
            return None
        draft = self.read_draft(raw.get(Field.DRAFT))
        target = self.read_entry(raw.get(Field.TARGET))
        patch = self.read_patch(raw.get(Field.PATCH))
        complete = {
            ChangeKind.CREATE: draft is not None,
            ChangeKind.UPDATE: target is not None and patch is not None,
            ChangeKind.DELETE: target is not None,
        }
        return ProposedChange(kind, draft=draft, target=target, patch=patch) if complete[kind] else None

    def write_draft(self, draft: EventDraft) -> dict[str, Any]:
        """The exact event a waiting change would add."""
        return {
            Field.EVENT_ID: draft.event_id,
            Field.SUMMARY: draft.summary,
            Field.DESCRIPTION: draft.description,
            Field.LOCATION: draft.location,
            Field.COLOUR_ID: draft.colour_id,
            Field.TIMING: self.write_timing(draft.timing),
            Field.TIME_ZONE: draft.time_zone,
            Field.SOURCE_MESSAGE_ID: draft.source_message_id,
        }

    def read_draft(self, raw: Any) -> EventDraft | None:
        """The event to add, or None."""
        if not isinstance(raw, Mapping):
            return None
        timing = self.read_timing(raw.get(Field.TIMING))
        texts = [raw.get(name) for name in (Field.EVENT_ID, Field.SUMMARY, Field.COLOUR_ID, Field.TIME_ZONE)]
        if timing is None or not all(isinstance(text, str) for text in texts):
            return None
        location = raw.get(Field.LOCATION)
        return EventDraft(
            event_id=texts[0],
            summary=texts[1],
            description=str(raw.get(Field.DESCRIPTION) or Separator.EMPTY),
            location=location if isinstance(location, str) else None,
            colour_id=texts[2],
            timing=timing,
            time_zone=texts[3],
            source_message_id=str(raw.get(Field.SOURCE_MESSAGE_ID) or Separator.EMPTY),
        )

    def write_patch(self, patch: EventPatch) -> dict[str, Any]:
        """What a waiting change would change."""
        return {
            Field.TITLE: patch.title,
            Field.COLOUR_ID: patch.colour_id,
            Field.TIMING: self.write_timing(patch.timing) if patch.timing is not None else None,
        }

    def read_patch(self, raw: Any) -> EventPatch | None:
        """What to change, or None."""
        if not isinstance(raw, Mapping):
            return None
        title, colour_id = raw.get(Field.TITLE), raw.get(Field.COLOUR_ID)
        return EventPatch(
            title=title if isinstance(title, str) else None,
            colour_id=colour_id if isinstance(colour_id, str) else None,
            timing=self.read_timing(raw.get(Field.TIMING)),
        )

    def write_timing(self, timing: EventTiming) -> dict[str, Any]:
        """A time range or a whole day."""
        return {
            Field.START: timing.start.isoformat() if timing.start is not None else None,
            Field.END: timing.end.isoformat() if timing.end is not None else None,
            Field.DAY: timing.day.isoformat() if timing.day is not None else None,
            Field.NEEDS_DATE: timing.needs_date,
        }

    def read_timing(self, raw: Any) -> EventTiming | None:
        """A time range or a whole day, or None when it is neither."""
        if not isinstance(raw, Mapping):
            return None
        start, end, day = self._moment(raw.get(Field.START)), self._moment(raw.get(Field.END)), self._day(raw.get(Field.DAY))
        if day is None and (start is None or end is None):
            return None
        return EventTiming(start=start, end=end, day=day, needs_date=raw.get(Field.NEEDS_DATE) is True)

    def _moment(self, value: Any) -> datetime | None:
        if not isinstance(value, str):
            return None
        try:
            moment = datetime.fromisoformat(value)
        except ValueError:
            return None
        return moment if moment.tzinfo is not None else None

    def _day(self, value: Any) -> date | None:
        if not isinstance(value, str):
            return None
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None

    def _list(self, value: Any) -> list[Any]:
        return value if isinstance(value, list) else []
