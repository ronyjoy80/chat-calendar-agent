"""Firestore ledger, Cloud Tasks queue, and how Google client errors map to retry or give up."""

from __future__ import annotations

import hashlib
import json
import unittest
from datetime import timedelta, timezone

from google.api_core import exceptions as google_exceptions
from google.cloud import tasks_v2

from agent.adapters.cloud_tasks.queue import CloudTasksQueue
from agent.adapters.firestore.ledger import FirestoreMessageLedger
from agent.adapters.google_errors import GoogleApiErrorMapper
from agent.constants.app import Defaults, Encoding
from agent.constants.categories import LedgerStatus
from agent.constants.http import ContentType, HttpHeader
from agent.constants.limits import Limit
from agent.constants.storage import FirestoreCollection, LedgerField, TaskField
from agent.core.config import ProjectSettings, QueueSettings
from agent.core.errors import PermanentIntegrationError, TransientIntegrationError
from agent.domain.codec import InboundMessageCodec
from tests.constants.adapters import GoogleSample
from tests.constants.checks import PatchTarget
from tests.constants.values import SampleValue
from tests.support.doubles import FakeFirestore, FakeTasksClient
from tests.support.fakes import FixedClock
from tests.support.samples import SampleData


class GoogleApiErrorMapperTest(unittest.TestCase):
    """Passing Google failures are retried; the rest are not."""

    def test_passing_failures(self) -> None:
        mapper = GoogleApiErrorMapper()
        for error_class in (*GoogleApiErrorMapper.TRANSIENT, google_exceptions.RetryError):
            with self.subTest(error=error_class.__name__):
                error = error_class(GoogleSample.REASON, None) if error_class is google_exceptions.RetryError else error_class(GoogleSample.REASON)
                self.assertIsInstance(mapper.map(error), TransientIntegrationError)

    def test_other_failures_are_permanent(self) -> None:
        for error in (google_exceptions.PermissionDenied(GoogleSample.REASON), google_exceptions.NotFound(GoogleSample.REASON)):
            with self.subTest(error=type(error).__name__):
                self.assertIsInstance(GoogleApiErrorMapper().map(error), PermanentIntegrationError)


class FirestoreMessageLedgerTest(unittest.TestCase):
    """FirestoreMessageLedger claims each message once and remembers its events."""

    def setUp(self) -> None:
        self.client = FakeFirestore(google_exceptions.AlreadyExists(GoogleSample.REASON))
        self.ledger = FirestoreMessageLedger(self.client, FixedClock(), GoogleApiErrorMapper())  # type: ignore[arg-type]
        self.key = hashlib.sha256(SampleValue.MESSAGE_ID.encode(Encoding.UTF8)).hexdigest()

    def test_first_claim_wins_and_repeats_lose(self) -> None:
        self.assertTrue(self.ledger.claim(SampleData.message()))
        self.assertFalse(self.ledger.claim(SampleData.message()))
        self.assertEqual([FirestoreCollection.MESSAGES], self.client.collections)

    def test_claim_stores_sender_status_and_expiry(self) -> None:
        self.ledger.claim(SampleData.message())
        document = self.client.documents[self.key]
        now = SampleData.now().astimezone(timezone.utc)
        self.assertEqual(SampleValue.SENDER, document[LedgerField.SENDER])
        self.assertEqual(LedgerStatus.QUEUED.value, document[LedgerField.STATUS])
        self.assertEqual(now + timedelta(days=Limit.LEDGER_TTL_DAYS), document[LedgerField.EXPIRES_AT])

    def test_events_and_status_are_merged_into_the_record(self) -> None:
        self.ledger.claim(SampleData.message())
        self.ledger.record_events(SampleValue.MESSAGE_ID, [SampleValue.EVENT_ID, SampleValue.OTHER_EVENT_ID])
        self.ledger.mark(SampleValue.MESSAGE_ID, LedgerStatus.DONE)
        record = self.ledger.record(SampleValue.MESSAGE_ID)
        assert record is not None
        self.assertEqual(SampleValue.SENDER, record.sender)
        self.assertEqual(LedgerStatus.DONE, record.status)
        self.assertEqual((SampleValue.EVENT_ID, SampleValue.OTHER_EVENT_ID), record.event_ids)

    def test_release_forgets_the_claim(self) -> None:
        self.ledger.claim(SampleData.message())
        self.ledger.release(SampleValue.MESSAGE_ID)
        self.assertIsNone(self.ledger.record(SampleValue.MESSAGE_ID))
        self.assertTrue(self.ledger.claim(SampleData.message()))

    def test_unknown_status_reads_as_failed(self) -> None:
        self.client.documents[self.key] = {LedgerField.STATUS: GoogleSample.REASON}
        record = self.ledger.record(SampleValue.MESSAGE_ID)
        assert record is not None
        self.assertEqual(LedgerStatus.FAILED, record.status)
        self.assertEqual(SampleValue.MESSAGE_ID, record.message_id)

    def test_firestore_failures_are_mapped(self) -> None:
        self.client.error = google_exceptions.ServiceUnavailable(GoogleSample.REASON)
        with self.assertRaises(TransientIntegrationError):
            self.ledger.claim(SampleData.message())
        self.client.error = google_exceptions.PermissionDenied(GoogleSample.REASON)
        with self.assertRaises(PermanentIntegrationError):
            self.ledger.mark(SampleValue.MESSAGE_ID, LedgerStatus.DONE)


class CloudTasksQueueTest(unittest.TestCase):
    """CloudTasksQueue sends a signed POST to the private worker."""

    def setUp(self) -> None:
        self.settings = QueueSettings(
            Defaults.TASKS_LOCATION, Defaults.TASKS_QUEUE, SampleValue.WORKER_URL, SampleValue.SERVICE_ACCOUNT
        )

    def queue(self, client: FakeTasksClient) -> CloudTasksQueue:
        return CloudTasksQueue(
            client,  # type: ignore[arg-type]
            ProjectSettings(SampleValue.PROJECT),
            self.settings,
            InboundMessageCodec(),
            GoogleApiErrorMapper(),
        )

    def test_task_is_an_oidc_signed_post_with_the_message(self) -> None:
        client = FakeTasksClient()
        with self.assertLogs():
            self.queue(client).enqueue(SampleData.message())
        parent, task = client.created[0]
        self.assertEqual(PatchTarget.QUEUE_PATH.format(SampleValue.PROJECT, Defaults.TASKS_LOCATION, Defaults.TASKS_QUEUE), parent)
        request = task.http_request
        self.assertEqual(tasks_v2.HttpMethod.POST, request.http_method)
        self.assertEqual(SampleValue.WORKER_URL, request.url)
        self.assertEqual(ContentType.JSON, request.headers[HttpHeader.CONTENT_TYPE])
        self.assertEqual(SampleValue.SERVICE_ACCOUNT, request.oidc_token.service_account_email)
        self.assertEqual(SampleValue.WORKER_URL, request.oidc_token.audience)
        self.assertEqual(SampleValue.MESSAGE_ID, json.loads(request.body)[TaskField.MESSAGE_ID])

    def test_queue_failures_are_mapped(self) -> None:
        client = FakeTasksClient(google_exceptions.ServiceUnavailable(GoogleSample.REASON))
        with self.assertLogs(), self.assertRaises(TransientIntegrationError):
            self.queue(client).enqueue(SampleData.message())
