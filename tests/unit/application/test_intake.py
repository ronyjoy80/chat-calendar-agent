"""The webhook side: signed deliveries are queued once; strangers, repeats and bad signatures are not."""

from __future__ import annotations

import logging
import unittest

from agent.constants.categories import LedgerStatus, MessageKind
from agent.core.errors import TransientIntegrationError, WebhookRejected
from agent.domain.models import IntakeReport
from tests.constants.paths import FixtureName, FixtureValue
from tests.constants.values import SampleValue
from tests.support.harness import WebhookHarness
from tests.support.requests import FixtureLoader, RequestFactory


class WebhookIntakeTest(unittest.TestCase):
    """WebhookIntake: signature, allow-list, repeat check, queue."""

    def setUp(self) -> None:
        self.harness = WebhookHarness()
        self.requests = RequestFactory()
        self.fixtures = FixtureLoader()

    def receive(self, name: str) -> IntakeReport:
        return self.harness.intake.receive(self.requests.signed_post(self.fixtures.load(name)))

    def test_message_from_you_is_claimed_and_queued(self) -> None:
        report = self.receive(FixtureName.TEXT)
        self.assertEqual(1, report.queued)
        self.assertEqual([SampleValue.MESSAGE_ID], [message.message_id for message in self.harness.queue.queued])
        self.assertEqual(LedgerStatus.QUEUED, self.harness.ledger.status_of(SampleValue.MESSAGE_ID))

    def test_repeat_delivery_is_skipped(self) -> None:
        self.receive(FixtureName.TEXT)
        report = self.receive(FixtureName.TEXT)
        self.assertEqual(0, report.queued)
        self.assertEqual(1, report.duplicates)
        self.assertEqual(1, len(self.harness.queue.queued))

    def test_stranger_is_ignored(self) -> None:
        report = self.receive(FixtureName.STRANGER)
        self.assertEqual(1, report.blocked)
        self.assertEqual([], self.harness.queue.queued)
        self.assertIsNone(self.harness.ledger.record(FixtureValue.STRANGER_ID))

    def test_status_updates_queue_nothing(self) -> None:
        report = self.receive(FixtureName.STATUS)
        self.assertEqual(2, report.status_updates)
        self.assertEqual(0, report.queued)

    def test_failed_delivery_is_logged_with_its_reason(self) -> None:
        with self.assertLogs(level=logging.WARNING) as logs:
            report = self.receive(FixtureName.FAILED)
        self.assertEqual(0, report.queued)
        self.assertTrue(any(FixtureValue.FAILED_DETAILS in line for line in logs.output))
        self.assertFalse(any(SampleValue.SENDER in line for line in logs.output))

    def test_mixed_delivery(self) -> None:
        report = self.receive(FixtureName.TWO_MESSAGES)
        self.assertEqual((1, 0, 1, 1), (report.queued, report.duplicates, report.blocked, report.status_updates))

    def test_voice_note_and_button_are_queued_with_their_kind(self) -> None:
        self.receive(FixtureName.VOICE)
        self.receive(FixtureName.UNDO)
        self.assertEqual([MessageKind.AUDIO, MessageKind.BUTTON_REPLY], [m.kind for m in self.harness.queue.queued])

    def test_unsigned_delivery_is_refused_before_reading(self) -> None:
        request = self.requests.post(self.fixtures.load(FixtureName.TEXT))
        with self.assertRaises(WebhookRejected):
            self.harness.intake.receive(request)
        self.assertEqual({}, self.harness.ledger.records)

    def test_failed_queueing_releases_the_claim_so_meta_can_resend(self) -> None:
        self.harness.queue.error = TransientIntegrationError(SampleValue.PROJECT)
        with self.assertLogs(), self.assertRaises(TransientIntegrationError):
            self.receive(FixtureName.TEXT)
        self.assertEqual([SampleValue.MESSAGE_ID], self.harness.ledger.released)
        self.harness.queue.error = None
        self.assertEqual(1, self.receive(FixtureName.TEXT).queued)
