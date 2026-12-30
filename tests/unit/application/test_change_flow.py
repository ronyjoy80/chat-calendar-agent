"""From a request to a proposal (with clashes or a question), and from Yes to the calendar and memory."""

from __future__ import annotations

import unittest
from datetime import timedelta

from agent.application.clash_finder import ClashFinder
from agent.constants.calendar import EventColourId
from agent.constants.categories import ChangeKind, ColourWord, Intent
from agent.constants.limits import Limit
from agent.constants.replies import ChangeLine, ReplyText
from agent.domain.memory_policy import MemoryPolicy
from agent.domain.models import ChangeRequest, EventTiming, ExtractionResult, MemoryEntry, ProposedChange
from tests.constants.values import SampleText, SampleTime, SampleValue
from tests.support.fakes import FakeCalendar
from tests.support.harness import WorkerHarness
from tests.support.samples import SampleData


class ChangePlannerTest(unittest.TestCase):
    """ChangePlanner proposes changes with clash warnings, asks when unsure, and passes typed answers on."""

    def remembering(self, *results: ExtractionResult) -> WorkerHarness:
        harness = WorkerHarness(results=results)
        harness.conversation.save_memory(SampleValue.SENDER, [SampleData.entry()])
        return harness

    def update(self, **changes: object) -> ExtractionResult:
        return SampleData.result(ChangeRequest(Intent.UPDATE, target=SampleValue.LABEL, **changes))  # type: ignore[arg-type]

    def waiting_change(self, harness: WorkerHarness) -> ProposedChange:
        waiting = harness.conversation.waiting(SampleValue.SENDER)
        assert waiting is not None
        self.assertEqual(1, len(waiting.changes))
        return waiting.changes[0]

    def test_clash_is_listed_under_the_proposal(self) -> None:
        harness = WorkerHarness(items=(SampleData.item(),))
        harness.calendar.busy.append(SampleData.busy())
        with self.assertLogs():
            harness.send()
        body = harness.messenger.last_body()
        self.assertIn(ReplyText.CLASH_HEADER, body)
        clash = ReplyText.CLASH_LINE.format(title=SampleText.BUSY_TITLE, when=harness.composer.when(SampleData.busy().timing))
        self.assertIn(clash, body)

    def test_colour_change_for_the_last_event(self) -> None:
        harness = self.remembering(self.update(colour_id=EventColourId.TOMATO))
        with self.assertLogs():
            harness.send()
        change = self.waiting_change(harness)
        self.assertEqual((ChangeKind.UPDATE, SampleData.entry()), (change.kind, change.target))
        assert change.patch is not None
        self.assertEqual((EventColourId.TOMATO, None, None), (change.patch.colour_id, change.patch.timing, change.patch.title))
        self.assertIn(ReplyText.CHANGE_COLOUR.format(ColourWord.RED.value), harness.messenger.last_body())
        self.assertEqual([], harness.calendar.lookups)

    def test_move_keeps_the_length_and_is_checked_for_clashes(self) -> None:
        harness = self.remembering(self.update(start=SampleData.local(SampleTime.MOVED_START_LOCAL)))
        with self.assertLogs():
            harness.send()
        change = self.waiting_change(harness)
        moved = SampleData.timed(SampleTime.MOVED_START_LOCAL, SampleTime.MOVED_END_LOCAL)
        assert change.patch is not None
        self.assertEqual(moved, change.patch.timing)
        self.assertEqual([(moved.start, moved.end)], harness.calendar.lookups)

    def test_moved_event_is_no_clash_with_itself(self) -> None:
        harness = self.remembering(self.update(start=SampleData.local(SampleTime.MOVED_START_LOCAL)))
        itself = SampleData.busy(
            event_id=SampleValue.EVENT_ID, timing=SampleData.timed(SampleTime.MOVED_START_LOCAL, SampleTime.MOVED_END_LOCAL)
        )
        harness.calendar.busy.append(itself)
        with self.assertLogs():
            harness.send()
        self.assertNotIn(ReplyText.CLASH_HEADER, harness.messenger.last_body())

    def test_new_day_only_keeps_the_time_of_day(self) -> None:
        harness = self.remembering(self.update(day=SampleData.day(SampleTime.DAY)))
        with self.assertLogs():
            harness.send()
        change = self.waiting_change(harness)
        assert change.patch is not None
        expected = SampleData.timed(SampleTime.SAME_TIME_NEXT_DAY_START, SampleTime.SAME_TIME_NEXT_DAY_END)
        self.assertEqual(expected, change.patch.timing)

    def test_removal_is_proposed_without_a_clash_check(self) -> None:
        harness = self.remembering(SampleData.result(ChangeRequest(Intent.DELETE, target=SampleValue.LABEL)))
        with self.assertLogs():
            harness.send()
        self.assertEqual(ChangeKind.DELETE, self.waiting_change(harness).kind)
        self.assertEqual([], harness.calendar.lookups)

    def test_unknown_event_gets_a_note_and_nothing_waits(self) -> None:
        harness = self.remembering(SampleData.result(ChangeRequest(Intent.DELETE, target=SampleValue.UNKNOWN_LABEL)))
        with self.assertLogs():
            harness.send()
        self.assertEqual(ReplyText.NO_TARGET, harness.messenger.last_body())
        self.assertIsNone(harness.conversation.waiting(SampleValue.SENDER))

    def test_question_without_options_is_plain_text(self) -> None:
        asking = ExtractionResult(requests=(), transcript=None, question=SampleText.QUESTION)
        harness = WorkerHarness(results=(asking,))
        with self.assertLogs():
            harness.send()
        reply = harness.messenger.replies[-1]
        self.assertEqual((), reply.buttons)
        self.assertEqual([SampleText.QUESTION, ReplyText.QUESTION_FOOTER], reply.body.splitlines())
        waiting = harness.conversation.waiting(SampleValue.SENDER)
        assert waiting is not None
        self.assertTrue(waiting.asks)

    def test_typed_yes_or_no_with_nothing_waiting(self) -> None:
        for intent in (Intent.CONFIRM, Intent.DECLINE):
            with self.subTest(intent=intent):
                harness = WorkerHarness(results=(SampleData.result(ChangeRequest(intent)),))
                with self.assertLogs():
                    harness.send()
                self.assertEqual(ReplyText.NOTHING_WAITING, harness.messenger.last_body())

    def test_typed_yes_while_a_question_waits_keeps_the_question(self) -> None:
        harness = WorkerHarness(results=(SampleData.asking(), SampleData.result(ChangeRequest(Intent.CONFIRM))))
        with self.assertLogs():
            harness.send()
            harness.send(SampleData.message(message_id=SampleValue.OTHER_MESSAGE_ID, text=SampleText.TYPED_YES))
        self.assertEqual(ReplyText.NOTHING_WAITING, harness.messenger.last_body())
        self.assertIsNotNone(harness.conversation.waiting(SampleValue.SENDER))

    def test_typed_no_drops_the_waiting_change(self) -> None:
        decline = SampleData.result(ChangeRequest(Intent.DECLINE))
        harness = WorkerHarness(results=(SampleData.result(SampleData.create()), decline))
        with self.assertLogs():
            harness.send()
            harness.send(SampleData.message(message_id=SampleValue.OTHER_MESSAGE_ID))
        self.assertEqual(ReplyText.DECLINED, harness.messenger.last_body())
        self.assertIsNone(harness.conversation.waiting(SampleValue.SENDER))
        self.assertEqual({}, harness.calendar.events)


class ChangeApplierTest(unittest.TestCase):
    """After Yes: each change is written, memory is updated (E1 = touched last) and one reply says what was done."""

    def setUp(self) -> None:
        self.policy = MemoryPolicy()
        self.newer = SampleData.entry(event_id=SampleValue.OTHER_EVENT_ID, touched_at=SampleData.now() - timedelta(hours=1))
        self.older = SampleData.entry(touched_at=SampleData.now() - timedelta(hours=2))

    def applied(self, request: ChangeRequest, in_calendar: bool = True) -> WorkerHarness:
        """Remember two events (E1 = OTHER_EVENT_ID, E2 = EVENT_ID), propose `request`, and say Yes."""
        harness = WorkerHarness(results=(SampleData.result(request),))
        harness.conversation.save_memory(SampleValue.SENDER, [self.older, self.newer])
        if in_calendar:
            for entry in (self.older, self.newer):
                harness.calendar.events[entry.event_id] = SampleData.draft(event_id=entry.event_id)
        with self.assertLogs():
            harness.send()
            harness.yes()
        return harness

    def memory(self, harness: WorkerHarness) -> tuple[MemoryEntry, ...]:
        return harness.conversation.load(SampleValue.SENDER).memory

    def test_changed_event_becomes_e1(self) -> None:
        harness = self.applied(
            ChangeRequest(Intent.UPDATE, target=SampleValue.OTHER_LABEL, title=SampleText.NEW_TITLE, colour_id=EventColourId.TOMATO)
        )
        event = harness.calendar.events[SampleValue.EVENT_ID]
        self.assertEqual((SampleText.NEW_TITLE, EventColourId.TOMATO), (event.summary, event.colour_id))
        first = self.policy.find(self.memory(harness), SampleValue.LABEL)
        assert first is not None
        self.assertEqual((SampleValue.EVENT_ID, SampleText.NEW_TITLE, SampleData.now()), (first.event_id, first.title, first.touched_at))
        self.assertEqual(2, len(self.memory(harness)))

    def test_change_reply_has_no_undo_and_records_no_events(self) -> None:
        harness = self.applied(ChangeRequest(Intent.UPDATE, target=SampleValue.LABEL, colour_id=EventColourId.TOMATO))
        reply = harness.messenger.replies[-1]
        self.assertEqual((), reply.buttons)
        expected = ChangeLine.DONE[ChangeKind.UPDATE].format(
            title=SampleText.TITLE,
            when=harness.composer.when(SampleData.timed()),
            changes=ReplyText.CHANGE_COLOUR.format(ColourWord.RED.value),
        )
        self.assertEqual([ReplyText.DONE_HEADER, expected], reply.body.splitlines())
        record = harness.ledger.record(SampleValue.MESSAGE_ID)
        assert record is not None
        self.assertEqual((), record.event_ids)
        self.assertIsNone(harness.conversation.waiting(SampleValue.SENDER))

    def test_removal_deletes_and_forgets(self) -> None:
        harness = self.applied(ChangeRequest(Intent.DELETE, target=SampleValue.LABEL))
        self.assertEqual([SampleValue.OTHER_EVENT_ID], harness.calendar.deleted)
        self.assertEqual((self.older,), self.memory(harness))
        expected = ChangeLine.DONE[ChangeKind.DELETE].format(title=SampleText.TITLE, when=harness.composer.when(SampleData.timed()))
        self.assertIn(expected, harness.messenger.last_body())

    def test_event_removed_by_hand_is_reported_and_forgotten(self) -> None:
        harness = self.applied(
            ChangeRequest(Intent.UPDATE, target=SampleValue.LABEL, colour_id=EventColourId.TOMATO), in_calendar=False
        )
        self.assertIn(ReplyText.GONE_LINE.format(title=SampleText.TITLE), harness.messenger.last_body())
        self.assertEqual((self.older,), self.memory(harness))
        self.assertIsNone(harness.conversation.waiting(SampleValue.SENDER))

    def test_added_event_becomes_e1(self) -> None:
        harness = self.applied(SampleData.create(title=SampleText.NEW_TITLE))
        first = self.policy.find(self.memory(harness), SampleValue.LABEL)
        assert first is not None
        self.assertEqual(SampleText.NEW_TITLE, first.title)
        self.assertEqual(3, len(self.memory(harness)))


class ClashFinderTest(unittest.TestCase):
    """ClashFinder lists each overlapping event once, at most three, and skips all-day events."""

    def setUp(self) -> None:
        self.calendar = FakeCalendar()
        self.finder = ClashFinder(self.calendar)

    def test_at_most_three_and_each_once(self) -> None:
        self.calendar.busy.extend(SampleData.busy(event_id=str(number)) for number in range(Limit.MAX_CLASHES + 2))
        first = ProposedChange(ChangeKind.CREATE, draft=SampleData.draft())
        second = ProposedChange(ChangeKind.CREATE, draft=SampleData.draft(event_id=SampleValue.OTHER_EVENT_ID))
        found = self.finder.find([first, second])
        self.assertEqual(Limit.MAX_CLASHES, len(found))
        self.assertEqual(len(found), len({entry.event_id for entry in found}))

    def test_all_day_events_are_not_checked(self) -> None:
        all_day = EventTiming(None, None, SampleData.day(SampleTime.SATURDAY), False)
        self.calendar.busy.append(SampleData.busy())
        self.assertEqual((), self.finder.find([ProposedChange(ChangeKind.CREATE, draft=SampleData.draft(timing=all_day))]))
        self.assertEqual([], self.calendar.lookups)
