"""Taps on Yes, No, Undo and on an answer to a question: each acts only on what still waits for it."""

from __future__ import annotations

import unittest

from agent.application.handlers.button_base import ButtonAnswerRegistry
from agent.constants.calendar import EventColourId
from agent.constants.categories import ButtonAction, LedgerStatus
from agent.constants.replies import Emoji, ReplyText
from agent.constants.whatsapp import ButtonId
from agent.core.errors import TransientIntegrationError
from agent.domain.event_identity import EventIdentity
from agent.domain.models import Scratchpad
from tests.constants.values import SampleText, SampleValue
from tests.support.harness import WorkerHarness
from tests.support.samples import SampleData


class ButtonRegistryTest(unittest.TestCase):
    """Every button action has an answer."""

    def test_every_action_is_answered(self) -> None:
        self.assertEqual(set(ButtonAction), set(ButtonAnswerRegistry.keys()))


class YesNoTest(unittest.TestCase):
    """Yes writes the waiting change once; No drops it; old or foreign taps change nothing."""

    def setUp(self) -> None:
        self.harness = WorkerHarness(items=(SampleData.item(),))
        self.harness.send()
        self.event_id = EventIdentity().event_id(SampleValue.MESSAGE_ID, 0)

    def test_yes_adds_the_event_remembers_it_and_offers_undo(self) -> None:
        outcome = self.harness.yes()
        assert outcome is not None
        self.assertEqual([self.event_id], [event.event_id for event in outcome.events])
        self.assertEqual(EventColourId.BLUEBERRY, self.harness.calendar.events[self.event_id].colour_id)
        self.assertIsNone(self.harness.conversation.waiting(SampleValue.SENDER))
        memory = self.harness.conversation.load(SampleValue.SENDER).memory
        self.assertEqual([self.event_id], [entry.event_id for entry in memory])
        record = self.harness.ledger.record(SampleValue.MESSAGE_ID)
        assert record is not None
        self.assertEqual((self.event_id,), record.event_ids)
        reply = self.harness.messenger.replies[-1]
        self.assertEqual([ButtonId.UNDO.format(SampleValue.MESSAGE_ID)], reply.button_ids)
        self.assertTrue(reply.body.startswith(ReplyText.DONE_HEADER))
        self.assertTrue(reply.body.endswith(ReplyText.UNDO_HINT))
        reaction = self.harness.messenger.reactions[-1]
        self.assertEqual((SampleValue.MESSAGE_ID, Emoji.DONE), (reaction.message_id, reaction.emoji))

    def test_no_changes_nothing(self) -> None:
        self.harness.tap(ButtonId.NO.format(SampleValue.MESSAGE_ID))
        self.assertEqual({}, self.harness.calendar.events)
        self.assertIsNone(self.harness.conversation.waiting(SampleValue.SENDER))
        self.assertEqual(ReplyText.DECLINED, self.harness.messenger.last_body())

    def test_second_yes_is_stale_and_adds_nothing_more(self) -> None:
        self.harness.yes()
        with self.assertLogs():
            self.harness.yes()
        self.assertEqual(1, len(self.harness.calendar.events))
        self.assertEqual(ReplyText.STALE, self.harness.messenger.last_body())

    def test_yes_from_someone_else_does_nothing(self) -> None:
        with self.assertLogs():
            self.harness.tap(ButtonId.YES.format(SampleValue.MESSAGE_ID), sender=SampleValue.OTHER_SENDER)
        self.assertEqual({}, self.harness.calendar.events)
        self.assertIsNotNone(self.harness.conversation.waiting(SampleValue.SENDER))
        self.assertEqual(ReplyText.STALE, self.harness.messenger.last_body())

    def test_yes_on_a_replaced_proposal_does_nothing(self) -> None:
        self.harness.send(SampleData.message(message_id=SampleValue.OTHER_MESSAGE_ID))
        with self.assertLogs():
            self.harness.yes(SampleValue.MESSAGE_ID)
        self.assertEqual({}, self.harness.calendar.events)
        waiting = self.harness.conversation.waiting(SampleValue.SENDER)
        assert waiting is not None
        self.assertEqual(SampleValue.OTHER_MESSAGE_ID, waiting.message_id)
        self.assertEqual(ReplyText.REPLACED, self.harness.messenger.last_body())

    def test_yes_after_a_day_does_nothing(self) -> None:
        waiting = self.harness.conversation.waiting(SampleValue.SENDER)
        assert waiting is not None
        self.harness.conversation.hold(SampleValue.SENDER, Scratchpad(waiting.message_id, SampleData.now(), waiting.changes))
        with self.assertLogs():
            self.harness.yes()
        self.assertEqual({}, self.harness.calendar.events)
        self.assertEqual(ReplyText.STALE, self.harness.messenger.last_body())

    def test_failed_write_keeps_the_change_waiting_for_the_retry(self) -> None:
        self.harness.calendar.insert_error = TransientIntegrationError(SampleValue.PROJECT)
        with self.assertLogs(), self.assertRaises(TransientIntegrationError):
            self.harness.yes()
        self.assertIsNotNone(self.harness.conversation.waiting(SampleValue.SENDER))
        self.harness.calendar.insert_error = None
        self.harness.yes()
        self.assertEqual([self.event_id], list(self.harness.calendar.events))


class PickTest(unittest.TestCase):
    """A tapped answer is understood as if it were typed, with the question still in memory."""

    def setUp(self) -> None:
        self.harness = WorkerHarness(results=(SampleData.asking(), SampleData.result(SampleData.create())))
        self.harness.send()

    def test_question_is_sent_with_one_button_per_answer(self) -> None:
        reply = self.harness.messenger.replies[-1]
        expected = [ButtonId.PICK.format(SampleValue.MESSAGE_ID, number) for number in range(2)]
        self.assertEqual(expected, reply.button_ids)
        self.assertEqual([SampleText.OPTION, SampleText.OTHER_OPTION], [button.title for button in reply.buttons])
        self.assertEqual(SampleText.QUESTION, reply.body.splitlines()[0])
        waiting = self.harness.conversation.waiting(SampleValue.SENDER)
        assert waiting is not None
        self.assertTrue(waiting.asks)

    def test_tapped_answer_goes_to_the_model_then_a_proposal_follows(self) -> None:
        self.harness.tap(ButtonId.PICK.format(SampleValue.MESSAGE_ID, 1))
        request = self.harness.extractor.requests[-1]
        self.assertEqual(SampleText.OTHER_OPTION, request.text)
        assert request.memory.scratchpad is not None
        self.assertEqual(SampleText.QUESTION, request.memory.scratchpad.question)
        waiting = self.harness.conversation.waiting(SampleValue.SENDER)
        assert waiting is not None
        self.assertEqual(SampleValue.TAP_MESSAGE_ID, waiting.message_id)
        self.assertFalse(waiting.asks)
        yes = ButtonId.YES.format(SampleValue.TAP_MESSAGE_ID)
        self.assertIn(yes, self.harness.messenger.replies[-1].button_ids)

    def test_undo_works_for_an_event_added_after_a_tapped_answer(self) -> None:
        self.harness.tap(ButtonId.PICK.format(SampleValue.MESSAGE_ID, 0))
        self.harness.yes(SampleValue.TAP_MESSAGE_ID)
        self.assertEqual(1, len(self.harness.calendar.events))
        with self.assertLogs():
            self.harness.tap(ButtonId.UNDO.format(SampleValue.TAP_MESSAGE_ID))
        self.assertEqual({}, self.harness.calendar.events)

    def test_answer_number_out_of_range_or_not_a_number(self) -> None:
        for number in (7, SampleText.LONG_CHARACTER):
            with self.subTest(number=number):
                with self.assertLogs():
                    self.harness.tap(ButtonId.PICK.format(SampleValue.MESSAGE_ID, number))
                self.assertEqual(ReplyText.BUTTON_UNKNOWN, self.harness.messenger.last_body())
        self.assertEqual(1, len(self.harness.extractor.requests))

    def test_yes_on_a_question_is_stale(self) -> None:
        with self.assertLogs():
            self.harness.yes()
        self.assertEqual(ReplyText.STALE, self.harness.messenger.last_body())
        self.assertEqual({}, self.harness.calendar.events)


class UndoTest(unittest.TestCase):
    """Undo removes the events of one message, only for its sender, only once, and forgets them."""

    def setUp(self) -> None:
        self.harness = WorkerHarness(items=(SampleData.item(), SampleData.item(urgent=True)))
        self.harness.send()
        self.harness.yes()
        self.harness.messenger.replies.clear()

    def undo(self, sender: str = SampleValue.SENDER) -> None:
        with self.assertLogs():
            self.harness.tap(ButtonId.UNDO.format(SampleValue.MESSAGE_ID), sender=sender)

    def test_undo_removes_and_forgets_the_events(self) -> None:
        self.assertEqual(2, len(self.harness.calendar.events))
        self.undo()
        self.assertEqual({}, self.harness.calendar.events)
        self.assertEqual((), self.harness.conversation.load(SampleValue.SENDER).memory)
        self.assertEqual(LedgerStatus.UNDONE, self.harness.ledger.status_of(SampleValue.MESSAGE_ID))
        self.assertEqual(ReplyText.UNDONE.format(2), self.harness.messenger.last_body())

    def test_second_undo_does_nothing(self) -> None:
        self.undo()
        self.undo()
        self.assertEqual(2, len(self.harness.calendar.deleted))
        self.assertEqual(ReplyText.UNDO_NOTHING, self.harness.messenger.last_body())

    def test_someone_else_cannot_undo(self) -> None:
        self.undo(sender=SampleValue.OTHER_SENDER)
        self.assertEqual(2, len(self.harness.calendar.events))
        self.assertEqual(ReplyText.UNDO_NOTHING, self.harness.messenger.last_body())


class UnknownButtonTest(unittest.TestCase):
    """A tap the agent cannot place gets a short note and changes nothing."""

    def test_unknown_or_malformed_buttons_do_nothing(self) -> None:
        harness = WorkerHarness(items=(SampleData.item(),))
        harness.send()
        cases = {
            None: ReplyText.BUTTON_UNKNOWN,
            SampleValue.MESSAGE_ID: ReplyText.BUTTON_UNKNOWN,
            ButtonId.UNDO.format(SampleValue.BLANK.strip()): ReplyText.UNDO_NOTHING,
            ButtonId.UNDO.format(SampleValue.STRANGER): ReplyText.UNDO_NOTHING,
        }
        for button_id, reply in cases.items():
            with self.subTest(button_id=button_id):
                with self.assertLogs():
                    harness.tap(button_id)
                self.assertEqual(reply, harness.messenger.last_body())
        self.assertEqual({}, harness.calendar.events)
        self.assertIsNotNone(harness.conversation.waiting(SampleValue.SENDER))
