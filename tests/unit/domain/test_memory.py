"""The agent's memory: E1 is the event it touched last; old and extra entries are dropped."""

from __future__ import annotations

import unittest
from datetime import timedelta

from agent.constants.limits import Limit
from agent.domain.memory_policy import MemoryPolicy
from agent.domain.models import ConversationState, EventPatch, Scratchpad
from tests.constants.values import SampleText, SampleTime, SampleValue
from tests.support.samples import SampleData


class MemoryPolicyTest(unittest.TestCase):
    """MemoryPolicy orders, labels, finds, merges and forgets."""

    def setUp(self) -> None:
        self.policy = MemoryPolicy()
        self.older = SampleData.entry()
        self.newer = SampleData.entry(
            event_id=SampleValue.OTHER_EVENT_ID, title=SampleText.BUSY_TITLE, touched_at=SampleData.local(SampleTime.LATER_ADDED)
        )

    def test_e1_is_the_most_recently_touched(self) -> None:
        labelled = self.policy.labelled([self.older, self.newer])
        self.assertEqual([(SampleValue.LABEL, self.newer), (SampleValue.OTHER_LABEL, self.older)], labelled)

    def test_find_by_label_in_any_case(self) -> None:
        memory = [self.older, self.newer]
        self.assertEqual(self.newer, self.policy.find(memory, SampleValue.LABEL.lower()))
        self.assertIsNone(self.policy.find(memory, SampleValue.UNKNOWN_LABEL))
        self.assertIsNone(self.policy.find(memory, None))

    def test_changing_an_event_makes_it_e1(self) -> None:
        later = SampleData.local(SampleTime.LATER_ADDED) + timedelta(minutes=5)
        changed = self.older.patched(EventPatch(title=SampleText.NEW_TITLE), later)
        memory = self.policy.remember([self.older, self.newer], [changed], later)
        self.assertEqual(2, len(memory))
        self.assertEqual(changed, self.policy.find(memory, SampleValue.LABEL))

    def test_old_entries_are_dropped(self) -> None:
        stale = SampleData.entry(event_id=SampleValue.BUSY_EVENT_ID, touched_at=SampleData.local(SampleTime.LONG_AGO))
        memory = self.policy.remember([stale], [self.older], SampleData.now())
        self.assertEqual((self.older,), memory)

    def test_memory_is_capped(self) -> None:
        entries = [
            SampleData.entry(event_id=str(number), touched_at=SampleData.now() - timedelta(minutes=number))
            for number in range(Limit.MEMORY_ENTRIES + 5)
        ]
        memory = self.policy.remember([], entries, SampleData.now())
        self.assertEqual(Limit.MEMORY_ENTRIES, len(memory))
        self.assertEqual(entries[0], memory[0])

    def test_forget(self) -> None:
        self.assertEqual((self.newer,), self.policy.forget([self.older, self.newer], [SampleValue.EVENT_ID]))


class ConversationStateTest(unittest.TestCase):
    """A scratchpad past its time is no longer waiting."""

    def test_expired_scratchpad_is_dropped(self) -> None:
        waiting = Scratchpad(SampleValue.MESSAGE_ID, SampleData.now(), question=SampleText.QUESTION)
        state = ConversationState(memory=(SampleData.entry(),), scratchpad=waiting)
        self.assertIsNone(state.at(SampleData.now()).scratchpad)
        self.assertEqual(waiting, state.at(SampleData.now() - timedelta(seconds=1)).scratchpad)
        self.assertEqual(state.memory, state.at(SampleData.now()).memory)
        self.assertTrue(waiting.asks)
