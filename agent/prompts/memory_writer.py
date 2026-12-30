"""Writes the "What you remember" part of the prompt."""

from __future__ import annotations

from agent.constants.app import Separator
from agent.constants.gemini import MemoryPromptText
from agent.domain.change_text import ChangeText
from agent.domain.memory_policy import MemoryPolicy
from agent.domain.models import ConversationState, Scratchpad


class MemoryPromptWriter:
    """Lists the events the agent added or changed (E1 = the most recent) and what waits for the person's answer.

    Only titles, times and colours are written; never the person's earlier messages.
    """

    def __init__(self, memory: MemoryPolicy | None = None, text: ChangeText | None = None) -> None:
        self._memory = memory or MemoryPolicy()
        self._text = text or ChangeText()

    def write(self, state: ConversationState) -> str:
        """Return the memory section for `state` (its scratchpad already checked for expiry)."""
        lines = [MemoryPromptText.EVENTS_HEADER]
        lines.extend(
            MemoryPromptText.EVENT_LINE.format(
                label=label,
                title=entry.title,
                when=self._text.when(entry.timing),
                colour=self._text.colour(entry.colour_id),
            )
            for label, entry in self._memory.labelled(state.memory)
        )
        if not state.memory:
            lines.append(MemoryPromptText.NO_EVENTS)
        lines.append(Separator.EMPTY)
        lines.extend(self._waiting(state.scratchpad))
        return Separator.NEW_LINE.join(lines)

    def _waiting(self, scratchpad: Scratchpad | None) -> list[str]:
        if scratchpad is None:
            return [MemoryPromptText.NOTHING_WAITING]
        if scratchpad.asks:
            lines = [MemoryPromptText.QUESTION_HEADER, MemoryPromptText.WAITING_LINE.format(scratchpad.question)]
            lines.extend(
                MemoryPromptText.OPTION_LINE.format(number, option)
                for number, option in enumerate(scratchpad.options, start=1)
            )
            return lines
        lines = [MemoryPromptText.PROPOSAL_HEADER]
        lines.extend(MemoryPromptText.WAITING_LINE.format(self._text.proposed(change)) for change in scratchpad.changes)
        return lines
