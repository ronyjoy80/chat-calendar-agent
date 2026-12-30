"""The real functions-framework loads main.py and routes HTTP requests to every entry point."""

from __future__ import annotations

import unittest

import functions_framework
from flask.testing import FlaskClient

from agent.constants.http import HttpStatus
from agent.constants.whatsapp import WebhookParam
from tests.constants.framework import FrameworkSample
from tests.constants.paths import FixtureName
from tests.constants.values import SampleValue
from tests.constants.webhook import WebhookSample
from tests.support.harness import StubContainer
from tests.support.paths import ProjectPaths
from tests.support.requests import FixtureLoader, RequestFactory


class FunctionsFrameworkTest(unittest.TestCase):
    """Cloud Run runs main.py through functions-framework; this drives the same app locally."""

    def setUp(self) -> None:
        StubContainer.install(self)
        self.source = str(ProjectPaths.ROOT / FrameworkSample.MAIN_FILE)

    def client(self, target: str) -> FlaskClient:
        return functions_framework.create_app(target=target, source=self.source).test_client()

    def test_webhook_answers_the_subscription_check(self) -> None:
        query = {
            WebhookParam.MODE: WebhookParam.SUBSCRIBE,
            WebhookParam.VERIFY_TOKEN: SampleValue.VERIFY_TOKEN,
            WebhookParam.CHALLENGE: WebhookSample.CHALLENGE,
        }
        response = self.client(FrameworkSample.WEBHOOK_TARGET).get(FrameworkSample.ROOT_PATH, query_string=query)
        self.assertEqual(HttpStatus.OK, response.status_code)
        self.assertEqual(WebhookSample.CHALLENGE, response.get_data(as_text=True))

    def test_webhook_accepts_a_signed_delivery_and_refuses_an_unsigned_one(self) -> None:
        body = FixtureLoader().load(FixtureName.TEXT)
        signed = RequestFactory().signed_post(body)
        client = self.client(FrameworkSample.WEBHOOK_TARGET)
        with self.assertLogs():
            accepted = client.post(FrameworkSample.ROOT_PATH, data=body, headers=dict(signed.headers))
            refused = client.post(FrameworkSample.ROOT_PATH, data=body)
        self.assertEqual(HttpStatus.OK, accepted.status_code)
        self.assertEqual(HttpStatus.FORBIDDEN, refused.status_code)

    def test_telegram_webhook_accepts_only_calls_with_the_secret(self) -> None:
        body = FixtureLoader().load(FixtureName.TELEGRAM_TEXT)
        headers = dict(RequestFactory().telegram_post(body).headers)
        client = self.client(FrameworkSample.TELEGRAM_TARGET)
        with self.assertLogs():
            accepted = client.post(FrameworkSample.ROOT_PATH, data=body, headers=headers)
            refused = client.post(FrameworkSample.ROOT_PATH, data=body)
        self.assertEqual(HttpStatus.OK, accepted.status_code)
        self.assertEqual(HttpStatus.FORBIDDEN, refused.status_code)

    def test_worker_refuses_get(self) -> None:
        response = self.client(FrameworkSample.WORKER_TARGET).get(FrameworkSample.ROOT_PATH)
        self.assertEqual(HttpStatus.METHOD_NOT_ALLOWED, response.status_code)
