"""The worker side: a queued message becomes a proposal and one reply, or a clear failure; Yes writes it."""

from __future__ import annotations

import unittest

from agent.constants.categories import Intent, LedgerStatus
from agent.constants.replies import Emoji, ReplyText
from agent.constants.whatsapp import ButtonId
from agent.core.errors import PermanentIntegrationError, TransientIntegrationError
from agent.domain.models import ChangeRequest
from tests.constants.values import SampleText, SampleValue
from tests.support.harness import WorkerHarness
from tests.support.samples import SampleData


class MessagePipelineTest(unittest.TestCase):
    """MessagePipeline runs handlers and handles their failures."""

    def test_text_with_an_action_item_proposes_it_and_adds_nothing_yet(self) -> None:
        harness = WorkerHarness(items=(SampleData.item(),))
        outcome = harness.send()
        assert outcome is not None
        self.assertEqual((), outcome.events)
        self.assertEqual({}, harness.calendar.events)
        self.assertIsNotNone(harness.conversation.waiting(SampleValue.SENDER))
        self.assertEqual(LedgerStatus.DONE, harness.ledger.status_of(SampleValue.MESSAGE_ID))
        self.assertEqual([], harness.messenger.reactions)
        self.assertEqual(1, len(harness.messenger.replies))
        reply = harness.messenger.replies[0]
        expected = [ButtonId.YES.format(SampleValue.MESSAGE_ID), ButtonId.NO.format(SampleValue.MESSAGE_ID)]
        self.assertEqual(expected, reply.button_ids)
        self.assertTrue(reply.body.startswith(ReplyText.PROPOSAL_HEADER))
        self.assertEqual([SampleValue.MESSAGE_ID], harness.messenger.read)

    def test_typed_yes_adds_the_waiting_event(self) -> None:
        confirm = SampleData.result(ChangeRequest(Intent.CONFIRM))
        harness = WorkerHarness(results=(SampleData.result(SampleData.create()), confirm))
        harness.send()
        harness.send(SampleData.message(message_id=SampleValue.OTHER_MESSAGE_ID, text=SampleText.TYPED_YES))
        self.assertEqual(1, len(harness.calendar.events))
        self.assertIsNone(harness.conversation.waiting(SampleValue.SENDER))
        self.assertEqual([ButtonId.UNDO.format(SampleValue.MESSAGE_ID)], harness.messenger.replies[-1].button_ids)

    def test_nothing_to_do_gets_a_reaction_only(self) -> None:
        harness = WorkerHarness()
        harness.send()
        self.assertEqual([Emoji.NO_ACTION], [reaction.emoji for reaction in harness.messenger.reactions])
        self.assertEqual([], harness.messenger.replies)
        self.assertEqual({}, harness.calendar.events)
        self.assertIsNone(harness.conversation.waiting(SampleValue.SENDER))
        self.assertEqual(LedgerStatus.DONE, harness.ledger.status_of(SampleValue.MESSAGE_ID))

    def test_running_the_same_message_twice_keeps_one_proposal(self) -> None:
        harness = WorkerHarness(items=(SampleData.item(),))
        harness.send()
        harness.send()
        harness.yes()
        self.assertEqual(1, len(harness.calendar.events))

    def test_passing_failure_is_raised_for_a_retry(self) -> None:
        harness = WorkerHarness(extractor_error=TransientIntegrationError(SampleValue.PROJECT))
        with self.assertLogs(), self.assertRaises(TransientIntegrationError):
            harness.send()
        self.assertNotEqual(LedgerStatus.FAILED, harness.ledger.status_of(SampleValue.MESSAGE_ID))
        self.assertEqual([], harness.messenger.replies)

    def test_passing_failure_on_the_last_attempt_gives_up_politely(self) -> None:
        harness = WorkerHarness(extractor_error=TransientIntegrationError(SampleValue.PROJECT))
        with self.assertLogs():
            self.assertIsNone(harness.pipeline.process(SampleData.message(), final_attempt=True))
        self.assert_gave_up(harness)

    def test_permanent_failure_gives_up_at_once(self) -> None:
        harness = WorkerHarness(extractor_error=PermanentIntegrationError(SampleValue.PROJECT))
        with self.assertLogs():
            self.assertIsNone(harness.send())
        self.assert_gave_up(harness)

    def test_failed_read_receipt_does_not_stop_the_work(self) -> None:
        harness = WorkerHarness(items=(SampleData.item(),))
        harness.messenger.read_error = TransientIntegrationError(SampleValue.PROJECT)
        with self.assertLogs():
            harness.send()
        self.assertIsNotNone(harness.conversation.waiting(SampleValue.SENDER))

    def test_failed_apology_is_only_logged(self) -> None:
        harness = WorkerHarness(extractor_error=PermanentIntegrationError(SampleValue.PROJECT))
        harness.messenger.send_error = TransientIntegrationError(SampleValue.PROJECT)
        with self.assertLogs():
            self.assertIsNone(harness.send())
        self.assertEqual(LedgerStatus.FAILED, harness.ledger.status_of(SampleValue.MESSAGE_ID))

    def assert_gave_up(self, harness: WorkerHarness) -> None:
        self.assertEqual(LedgerStatus.FAILED, harness.ledger.status_of(SampleValue.MESSAGE_ID))
        self.assertEqual([Emoji.FAILED], [reaction.emoji for reaction in harness.messenger.reactions])
        self.assertEqual([ReplyText.FAILED], [reply.body for reply in harness.messenger.replies])
