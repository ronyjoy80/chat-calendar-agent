"""Turns what a message asks for into the exact changes to propose."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from agent.constants.categories import ChangeKind, Intent
from agent.constants.limits import Limit
from agent.domain.event_drafts import EventDraftBuilder
from agent.domain.memory_policy import MemoryPolicy
from agent.domain.models import (
    ChangeRequest,
    EventPatch,
    EventTiming,
    InboundMessage,
    MemoryEntry,
    ProposedChange,
)


@dataclass(frozen=True, slots=True)
class ChangeSet:
    """The changes to propose for one message, and how many asked for an event the agent does not remember."""

    changes: tuple[ProposedChange, ...]
    unknown_targets: int


class ProposedChangeBuilder:
    """Builds the changes to propose: new events as exact drafts, and changes or removals only for remembered events.

    Only events in memory (the ones the agent added or changed for you) can be changed, so
    an event you made yourself is never touched. A moved event keeps its length unless a new
    end is given.
    """

    def __init__(self, drafts: EventDraftBuilder, memory: MemoryPolicy, default_length: timedelta | None = None) -> None:
        self._drafts = drafts
        self._memory = memory
        self._default_length = default_length or timedelta(minutes=Limit.DEFAULT_EVENT_MINUTES)

    def build(
        self,
        requests: Sequence[ChangeRequest],
        memory: Sequence[MemoryEntry],
        message: InboundMessage,
        now: datetime,
        transcript: str | None,
    ) -> ChangeSet:
        """Return the changes for `requests`; yes / no requests are not changes and are left out."""
        changes: list[ProposedChange] = []
        unknown = 0
        for index, request in enumerate(requests):
            if request.intent is Intent.CREATE and request.item is not None:
                draft = self._drafts.build(request.item, message, index, now, transcript)
                changes.append(ProposedChange(ChangeKind.CREATE, draft=draft))
            elif request.intent in (Intent.UPDATE, Intent.DELETE):
                target = self._memory.find(memory, request.target)
                if target is None:
                    unknown += 1
                elif request.intent is Intent.DELETE:
                    changes.append(ProposedChange(ChangeKind.DELETE, target=target))
                else:
                    changes.append(ProposedChange(ChangeKind.UPDATE, target=target, patch=self._patch(request, target)))
        return ChangeSet(changes=tuple(changes), unknown_targets=unknown)

    def _patch(self, request: ChangeRequest, target: MemoryEntry) -> EventPatch:
        return EventPatch(title=request.title, colour_id=request.colour_id, timing=self._timing(request, target))

    def _timing(self, request: ChangeRequest, target: MemoryEntry) -> EventTiming | None:
        if request.start is not None:
            if request.end is not None and request.end > request.start:
                end = request.end
            else:
                end = request.start + self._length(target.timing)
            return EventTiming(start=request.start, end=end, day=None, needs_date=False)
        if request.day is not None:
            current = target.timing
            if current.start is not None and current.end is not None:
                # A timed event moved to another day keeps its time of day and its length.
                start = datetime.combine(request.day, current.start.timetz())
                return EventTiming(start=start, end=start + self._length(current), day=None, needs_date=False)
            return EventTiming(start=None, end=None, day=request.day, needs_date=False)
        return None

    def _length(self, timing: EventTiming) -> timedelta:
        # A timed event keeps its length when moved; an all-day one gets the default length.
        if timing.start is not None and timing.end is not None and timing.end > timing.start:
            return timing.end - timing.start
        return self._default_length
