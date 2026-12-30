"""The words of the agent's replies."""

from __future__ import annotations

from collections.abc import Sequence

from agent.constants.app import Separator
from agent.constants.replies import ReplyText
from agent.domain.change_text import ChangeText
from agent.domain.models import CalendarEntry, EventTiming, MemoryEntry, ProposedChange


class ReplyComposer:
    """Writes the short replies you see: what the agent proposes, what it did, what it asks, and what went wrong."""

    def __init__(self, text: ChangeText | None = None) -> None:
        self._text = text or ChangeText()

    def when(self, timing: EventTiming) -> str:
        """Describe an event's time the way a person would read it."""
        return self._text.when(timing)

    def proposal(self, changes: Sequence[ProposedChange], clashes: Sequence[CalendarEntry]) -> str:
        """The changes waiting for your Yes, one line each, with any clashes listed under them."""
        lines = [ReplyText.PROPOSAL_HEADER]
        lines.extend(self._text.proposed(change) for change in changes)
        if clashes:
            lines.append(ReplyText.CLASH_HEADER)
            lines.extend(
                ReplyText.CLASH_LINE.format(title=entry.title, when=self._text.when(entry.timing)) for entry in clashes
            )
        lines.append(ReplyText.PROPOSAL_FOOTER)
        return Separator.NEW_LINE.join(lines)

    def question(self, question: str) -> str:
        """A question when the agent is unsure what you mean, with how to answer it."""
        return Separator.NEW_LINE.join((question, ReplyText.QUESTION_FOOTER))

    def done_line(self, change: ProposedChange) -> str:
        """One line for a change that was made."""
        return self._text.done(change)

    def gone_line(self, target: MemoryEntry) -> str:
        """One line for an event that was no longer there to change."""
        return ReplyText.GONE_LINE.format(title=target.title)

    def done(self, lines: Sequence[str], added: bool) -> str:
        """What was done, one line each; with the Undo hint when something was added."""
        parts = [ReplyText.DONE_HEADER, *lines]
        if added:
            parts.append(ReplyText.UNDO_HINT)
        return Separator.NEW_LINE.join(parts)

    def undone(self, count: int) -> str:
        """Confirm how many events Undo removed."""
        return ReplyText.UNDONE.format(count)

    def undo_nothing(self) -> str:
        """Say there was nothing to undo."""
        return ReplyText.UNDO_NOTHING

    def declined(self) -> str:
        """Confirm that No left the calendar as it was."""
        return ReplyText.DECLINED

    def nothing_waiting(self) -> str:
        """Say a yes or no came with nothing waiting for it."""
        return ReplyText.NOTHING_WAITING

    def stale(self) -> str:
        """Say an answer came for a request that is no longer waiting."""
        return ReplyText.STALE

    def replaced(self) -> str:
        """Say an answer came for a request that a newer one replaced."""
        return ReplyText.REPLACED

    def no_target(self) -> str:
        """Say the event to change is not one the agent added or changed."""
        return ReplyText.NO_TARGET

    def button_unknown(self) -> str:
        """Say a tapped button is no longer in use."""
        return ReplyText.BUTTON_UNKNOWN

    def welcome(self) -> str:
        """Say what the agent does, with examples to try."""
        return ReplyText.WELCOME

    def unsupported(self) -> str:
        """Say which kinds of message the agent reads."""
        return ReplyText.UNSUPPORTED

    def audio_too_long(self) -> str:
        """Ask for a shorter voice note."""
        return ReplyText.AUDIO_TOO_LONG

    def failed(self) -> str:
        """Apologise for a message that could not be handled."""
        return ReplyText.FAILED
