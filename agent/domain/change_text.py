"""How events, times and changes read in a reply or in the prompt."""

from __future__ import annotations

from agent.constants.app import Separator
from agent.constants.calendar import ColourWordMap
from agent.constants.categories import ChangeKind
from agent.constants.gemini import MemoryPromptText
from agent.constants.replies import ChangeLine, ReplyText
from agent.constants.time import DateFormat, WhenText
from agent.domain.models import EventPatch, EventTiming, ProposedChange


class ChangeText:
    """Describes an event's time, its colour, and one change (as proposed or as done) the way a person reads them."""

    def when(self, timing: EventTiming) -> str:
        """Describe an event's time: "Sat 05 Dec, 04:00 PM–05:00 PM", "Sun 06 Dec (all day)" or "today (no date given)"."""
        if timing.needs_date:
            return WhenText.NEEDS_DATE
        if timing.day is not None:
            return WhenText.ALL_DAY.format(day=timing.day.strftime(DateFormat.DAY))
        if timing.start is None or timing.end is None:
            return WhenText.NEEDS_DATE
        return WhenText.TIMED.format(
            day=timing.start.strftime(DateFormat.DAY),
            start=timing.start.strftime(DateFormat.TIME),
            end=timing.end.strftime(DateFormat.TIME),
        )

    def colour(self, colour_id: str) -> str:
        """The colour's everyday name ("red"), or "default" for a colour the agent has no name for."""
        word = ColourWordMap.BY_ID.get(colour_id)
        return word.value if word is not None else MemoryPromptText.DEFAULT_COLOUR

    def patch(self, patch: EventPatch) -> str:
        """What a change does: "colour to red, time to Sat 05 Dec, 04:00 PM–04:30 PM"."""
        parts: list[str] = []
        if patch.title is not None:
            parts.append(ReplyText.CHANGE_TITLE.format(patch.title))
        if patch.timing is not None:
            parts.append(ReplyText.CHANGE_TIME.format(self.when(patch.timing)))
        if patch.colour_id is not None:
            parts.append(ReplyText.CHANGE_COLOUR.format(self.colour(patch.colour_id)))
        return Separator.LIST_JOIN.join(parts)

    def proposed(self, change: ProposedChange) -> str:
        """One line for a change waiting for your Yes."""
        return self._line(ChangeLine.PROPOSED[change.kind], change)

    def done(self, change: ProposedChange) -> str:
        """One line for a change that was made, worded like its proposal so you can see what changed."""
        return self._line(ChangeLine.DONE[change.kind], change)

    def _line(self, template: str, change: ProposedChange) -> str:
        # A change or removal names the event as it was, then what changed.
        if change.kind is ChangeKind.CREATE and change.draft is not None:
            return template.format(title=change.draft.summary, when=self.when(change.draft.timing))
        target = change.target
        if target is None:
            return Separator.EMPTY
        changes = self.patch(change.patch) if change.patch is not None else Separator.EMPTY
        return template.format(title=target.title, when=self.when(target.timing), changes=changes)
