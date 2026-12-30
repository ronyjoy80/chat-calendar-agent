"""What the two HTTPS endpoints answer, and how the Cloud Run entry names reach them."""

from __future__ import annotations

import types
import unittest
from typing import Any

import main
from agent.constants.categories import LedgerStatus
from agent.constants.http import ContentType, HttpHeader, HttpMethod, HttpStatus, ResponseBody
from agent.constants.limits import Limit
from agent.constants.replies import ReplyText
from agent.constants.whatsapp import WebhookParam
from agent.core.errors import ConfigurationError, TransientIntegrationError
from agent.interface.http_entrypoints import HttpEntrypoints
from agent.interface.http_messages import FrameworkRequestReader, InboundHttpRequest
from tests.constants.paths import FixtureName
from tests.constants.values import SampleText, SampleValue
from tests.constants.webhook import WebhookSample
from tests.support.doubles import FakeFrameworkRequest
from tests.support.harness import StubContainer, WebhookHarness, WorkerHarness
from tests.support.requests import FixtureLoader, RequestFactory
from tests.support.samples import SampleData


class WebhookEndpointTest(unittest.TestCase):
    """GET answers the subscription check; POST takes deliveries; 5xx makes Meta resend."""

    def setUp(self) -> None:
        self.harness = WebhookHarness()
        self.requests = RequestFactory()
        self.body = FixtureLoader().load(FixtureName.TEXT)

    def check_query(self, token: str) -> dict[str, str]:
        return {
            WebhookParam.MODE: WebhookParam.SUBSCRIBE,
            WebhookParam.VERIFY_TOKEN: token,
            WebhookParam.CHALLENGE: WebhookSample.CHALLENGE,
        }

    def test_subscription_check(self) -> None:
        reply = self.harness.endpoint.dispatch(self.requests.get(self.check_query(SampleValue.VERIFY_TOKEN)))
        self.assertEqual((WebhookSample.CHALLENGE, HttpStatus.OK), (reply.body, reply.status))
        with self.assertLogs():
            refused = self.harness.endpoint.dispatch(self.requests.get(self.check_query(SampleValue.APP_SECRET)))
        self.assertEqual(HttpStatus.FORBIDDEN, refused.status)

    def test_signed_delivery_is_accepted(self) -> None:
        with self.assertLogs():
            reply = self.harness.endpoint.dispatch(self.requests.signed_post(self.body))
        self.assertEqual((ResponseBody.OK, HttpStatus.OK), (reply.body, reply.status))
        self.assertEqual(1, len(self.harness.queue.queued))

    def test_unsigned_or_unreadable_delivery_is_refused(self) -> None:
        with self.assertLogs():
            unsigned = self.harness.endpoint.dispatch(self.requests.post(self.body))
            unreadable = self.harness.endpoint.dispatch(self.requests.signed_post(WebhookSample.NOT_JSON))
        self.assertEqual(HttpStatus.FORBIDDEN, unsigned.status)
        self.assertEqual(HttpStatus.BAD_REQUEST, unreadable.status)

    def test_queue_failure_asks_meta_to_resend(self) -> None:
        self.harness.queue.error = TransientIntegrationError(SampleValue.PROJECT)
        with self.assertLogs():
            reply = self.harness.endpoint.dispatch(self.requests.signed_post(self.body))
        self.assertEqual(HttpStatus.INTERNAL_ERROR, reply.status)

    def test_other_methods_are_not_allowed(self) -> None:
        reply = self.harness.endpoint.dispatch(InboundHttpRequest(method=WebhookSample.OTHER_MODE, body=bytes()))
        self.assertEqual(HttpStatus.METHOD_NOT_ALLOWED, reply.status)


class WorkerEndpointTest(unittest.TestCase):
    """The worker answers 200 when done or given up, 503 to retry, 500 on a deployment fault."""

    def setUp(self) -> None:
        self.requests = RequestFactory()

    def task_body(self, harness: WorkerHarness) -> bytes:
        return harness.codec.encode(SampleData.message())

    def test_message_is_processed(self) -> None:
        harness = WorkerHarness(items=(SampleData.item(),))
        with self.assertLogs():
            reply = harness.endpoint.dispatch(self.requests.task(self.task_body(harness)))
        self.assertEqual(HttpStatus.OK, reply.status)
        # The event waits for your Yes; nothing is in the calendar yet.
        self.assertIsNotNone(harness.conversation.waiting(SampleValue.SENDER))
        self.assertEqual({}, harness.calendar.events)

    def test_passing_failure_asks_for_a_retry_until_the_last_attempt(self) -> None:
        harness = WorkerHarness(extractor_error=TransientIntegrationError(SampleValue.PROJECT))
        with self.assertLogs():
            first = harness.endpoint.dispatch(self.requests.task(self.task_body(harness)))
            last = harness.endpoint.dispatch(self.requests.task(self.task_body(harness), Limit.TASK_MAX_ATTEMPTS - 1))
        self.assertEqual(HttpStatus.SERVICE_UNAVAILABLE, first.status)
        self.assertEqual(HttpStatus.OK, last.status)
        self.assertEqual(LedgerStatus.FAILED, harness.ledger.status_of(SampleValue.MESSAGE_ID))
        self.assertEqual([ReplyText.FAILED], [reply.body for reply in harness.messenger.replies])

    def test_deployment_fault_is_a_server_error(self) -> None:
        harness = WorkerHarness(extractor_error=ConfigurationError(SampleValue.PROJECT))
        with self.assertLogs():
            reply = harness.endpoint.dispatch(self.requests.task(self.task_body(harness)))
        self.assertEqual(HttpStatus.INTERNAL_ERROR, reply.status)

    def test_unreadable_task_is_dropped(self) -> None:
        harness = WorkerHarness()
        with self.assertLogs():
            reply = harness.endpoint.dispatch(self.requests.task(SampleText.NOT_JSON))
        self.assertEqual((ResponseBody.DROPPED, HttpStatus.OK), (reply.body, reply.status))

    def test_only_post_is_allowed(self) -> None:
        reply = WorkerHarness().endpoint.dispatch(self.requests.get({}))
        self.assertEqual(HttpStatus.METHOD_NOT_ALLOWED, reply.status)

    def test_attempt_number_comes_from_the_retry_header(self) -> None:
        endpoint = WorkerHarness().endpoint
        self.assertEqual(1, endpoint.attempt(self.requests.task(bytes())))
        self.assertEqual(3, endpoint.attempt(self.requests.task(bytes(), 2)))
        odd = self.requests.post(bytes(), {HttpHeader.TASK_RETRY_COUNT: SampleText.TITLE})
        self.assertEqual(1, endpoint.attempt(odd))


class HttpEntrypointsTest(unittest.TestCase):
    """main.py exposes plain functions that read the Flask request and answer through the endpoints."""

    def setUp(self) -> None:
        StubContainer.install(self)

    def flask_request(self, method: str, body: bytes = bytes(), args: dict[str, Any] | None = None) -> FakeFrameworkRequest:
        return FakeFrameworkRequest(method, body, {HttpHeader.CONTENT_TYPE: ContentType.JSON}, args or {})

    def test_main_binds_plain_functions(self) -> None:
        # functions-framework only accepts plain function objects as entry points.
        self.assertIsInstance(main.whatsapp_webhook, types.FunctionType)
        self.assertIsInstance(main.process_task, types.FunctionType)

    def test_webhook_entry_answers_the_subscription_check(self) -> None:
        query = {
            WebhookParam.MODE: WebhookParam.SUBSCRIBE,
            WebhookParam.VERIFY_TOKEN: SampleValue.VERIFY_TOKEN,
            WebhookParam.CHALLENGE: WebhookSample.CHALLENGE,
        }
        body, status, headers = main.whatsapp_webhook(self.flask_request(HttpMethod.GET.lower(), args=query))
        self.assertEqual((WebhookSample.CHALLENGE, HttpStatus.OK), (body, status))
        self.assertEqual(ContentType.TEXT, headers[HttpHeader.CONTENT_TYPE])

    def test_worker_entry_refuses_get(self) -> None:
        _, status, _ = main.process_task(self.flask_request(HttpMethod.GET))
        self.assertEqual(HttpStatus.METHOD_NOT_ALLOWED, status)

    def test_reader_lower_cases_headers_and_upper_cases_the_method(self) -> None:
        request = FrameworkRequestReader().read(self.flask_request(HttpMethod.POST.lower(), SampleValue.AUDIO_BYTES))
        self.assertEqual(HttpMethod.POST, request.method)
        self.assertEqual(ContentType.JSON, request.header(HttpHeader.CONTENT_TYPE.upper()))
        self.assertEqual(SampleValue.AUDIO_BYTES, request.body)
