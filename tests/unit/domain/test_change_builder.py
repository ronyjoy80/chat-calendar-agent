"""What a message asks for becomes exact changes; only remembered events can be changed."""

from __future__ import annotations

import unittest
from datetime import timedelta

from agent.constants.categories import ChangeKind, Intent
from agent.constants.limits import Limit
from agent.domain.change_builder import ProposedChangeBuilder
from agent.domain.colour_policy import ColourPolicy
from agent.domain.event_drafts import EventDraftBuilder
from agent.domain.event_identity import EventIdentity
from agent.domain.memory_policy import MemoryPolicy
from agent.domain.models import ChangeRequest, EventTiming
from agent.domain.scheduling import EventTimePolicy
from tests.constants.values import SampleTime, SampleValue
from tests.support.samples import SampleData


class ProposedChangeBuilderTest(unittest.TestCase):
    """ProposedChangeBuilder keeps an event's length when it moves and skips yes / no answers."""

    def setUp(self) -> None:
        drafts = EventDraftBuilder(EventTimePolicy(), ColourPolicy(), EventIdentity(), SampleData.zone().key)
        self.builder = ProposedChangeBuilder(drafts, MemoryPolicy())
        self.moved = SampleData.local(SampleTime.MOVED_START_LOCAL)

    def build(self, request: ChangeRequest, timing: EventTiming | None = None) -> EventTiming | None:
        entry = SampleData.entry(timing=timing) if timing is not None else SampleData.entry()
        built = self.builder.build([request], [entry], SampleData.message(), SampleData.now(), None)
        patch = built.changes[0].patch
        assert patch is not None
        return patch.timing

    def test_new_end_is_used_only_when_after_the_start(self) -> None:
        later_end = self.moved + timedelta(hours=3)
        request = ChangeRequest(Intent.UPDATE, target=SampleValue.LABEL, start=self.moved, end=later_end)
        self.assertEqual(EventTiming(self.moved, later_end, None, False), self.build(request))
        backwards = ChangeRequest(Intent.UPDATE, target=SampleValue.LABEL, start=self.moved, end=self.moved)
        self.assertEqual(SampleData.timed(SampleTime.MOVED_START_LOCAL, SampleTime.MOVED_END_LOCAL), self.build(backwards))

    def test_all_day_event_moved_to_a_time_gets_the_default_length(self) -> None:
        all_day = EventTiming(None, None, SampleData.day(SampleTime.SATURDAY), False)
        timing = self.build(ChangeRequest(Intent.UPDATE, target=SampleValue.LABEL, start=self.moved), all_day)
        self.assertEqual(EventTiming(self.moved, self.moved + timedelta(minutes=Limit.DEFAULT_EVENT_MINUTES), None, False), timing)

    def test_all_day_event_moved_to_another_day_stays_all_day(self) -> None:
        all_day = EventTiming(None, None, SampleData.day(SampleTime.SATURDAY), False)
        new_day = SampleData.day(SampleTime.DAY)
        timing = self.build(ChangeRequest(Intent.UPDATE, target=SampleValue.LABEL, day=new_day), all_day)
        self.assertEqual(EventTiming(None, None, new_day, False), timing)

    def test_yes_no_answers_are_not_changes(self) -> None:
        requests = [ChangeRequest(Intent.CONFIRM), ChangeRequest(Intent.DECLINE), SampleData.create()]
        built = self.builder.build(requests, [], SampleData.message(), SampleData.now(), None)
        self.assertEqual([ChangeKind.CREATE], [change.kind for change in built.changes])
        self.assertEqual(0, built.unknown_targets)
        draft = built.changes[0].draft
        assert draft is not None
        self.assertEqual(EventIdentity().event_id(SampleValue.MESSAGE_ID, 2), draft.event_id)

    def test_unknown_targets_are_counted(self) -> None:
        requests = [ChangeRequest(Intent.DELETE, target=SampleValue.UNKNOWN_LABEL), ChangeRequest(Intent.UPDATE, target=None)]
        built = self.builder.build(requests, [SampleData.entry()], SampleData.message(), SampleData.now(), None)
        self.assertEqual(((), 2), (built.changes, built.unknown_targets))
