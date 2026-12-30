"""The HTTPS client the chat-app adapters share: JSON calls, failures, and voice-note downloads."""

from __future__ import annotations

import io
import traceback
import unittest
from email.message import Message
from urllib.error import HTTPError, URLError

from agent.adapters.http.json_client import JsonHttpClient
from agent.constants.app import Separator
from agent.constants.http import ContentType, HttpHeader, HttpMethod, HttpStatus
from agent.constants.limits import Limit
from agent.core.errors import AudioTooLongError, PermanentIntegrationError, TransientIntegrationError
from tests.constants.adapters import HttpSample
from tests.constants.values import SampleValue
from tests.support.doubles import FakeOpener, NoSleep


class JsonHttpClientTest(unittest.TestCase):
    """JsonHttpClient sorts failures into retry or give up, and never shows the address it called."""

    def client(self, *outcomes: bytes | BaseException) -> tuple[JsonHttpClient, FakeOpener]:
        opener = FakeOpener(*outcomes)
        return JsonHttpClient(HttpSample.SERVICE, HttpSample.HEADERS, opener), opener  # type: ignore[arg-type]

    def http_error(self, code: int) -> HTTPError:
        return HTTPError(HttpSample.URL, code, HttpSample.ERROR_REASON, Message(), io.BytesIO(HttpSample.ERROR_DETAIL))

    def test_post_sends_json_with_the_headers(self) -> None:
        client, opener = self.client(HttpSample.OK_JSON)
        answer = client.post_json(HttpSample.URL, {HttpSample.FIELD: SampleValue.SENDER})
        request = opener.requests[0]
        self.assertEqual(HttpSample.URL, request.full_url)
        self.assertEqual(HttpMethod.POST, request.get_method())
        self.assertEqual(HttpSample.HEADER_VALUE, request.get_header(HttpSample.HEADER))
        self.assertEqual(ContentType.JSON, request.get_header(HttpHeader.CONTENT_TYPE.capitalize()))
        self.assertIn(SampleValue.SENDER.encode(), request.data)
        self.assertIn(HttpSample.FIELD, answer)

    def test_rate_limit_and_server_errors_are_retried_then_passed_on(self) -> None:
        for code in (HttpStatus.TOO_MANY_REQUESTS, HttpStatus.SERVICE_UNAVAILABLE):
            client, opener = self.client(self.http_error(code))
            with self.subTest(code=code), NoSleep(), self.assertLogs(), self.assertRaises(TransientIntegrationError):
                client.get_json(HttpSample.URL)
            self.assertEqual(Limit.RETRY_ATTEMPTS, len(opener.requests))

    def test_a_retry_that_works_returns_the_answer(self) -> None:
        client, _ = self.client(self.http_error(HttpStatus.SERVICE_UNAVAILABLE), HttpSample.OK_JSON)
        with NoSleep(), self.assertLogs():
            self.assertIn(HttpSample.FIELD, client.get_json(HttpSample.URL))

    def test_other_client_errors_are_not_retried(self) -> None:
        client, opener = self.client(self.http_error(HttpStatus.BAD_REQUEST))
        with self.assertRaises(PermanentIntegrationError) as raised:
            client.post_json(HttpSample.URL, {})
        self.assertEqual(1, len(opener.requests))
        self.assertIn(str(HttpStatus.BAD_REQUEST), str(raised.exception))
        self.assertIn(HttpSample.SERVICE, str(raised.exception))

    def test_network_failure_is_passing(self) -> None:
        client, _ = self.client(URLError(HttpSample.NETWORK_DOWN))
        with NoSleep(), self.assertLogs(), self.assertRaises(TransientIntegrationError):
            client.get_json(HttpSample.URL)

    def test_the_address_is_never_shown(self) -> None:
        # Telegram's addresses hold the bot token, so neither the logs nor a printed traceback may carry one.
        for outcome in (self.http_error(HttpStatus.SERVICE_UNAVAILABLE), URLError(HttpSample.NETWORK_DOWN)):
            client, _ = self.client(outcome)
            with self.subTest(outcome=outcome), NoSleep(), self.assertLogs() as logs:
                with self.assertRaises(TransientIntegrationError) as raised:
                    client.post_json(HttpSample.URL, {})
            printed = Separator.NEW_LINE.join([*logs.output, *traceback.format_exception_only(raised.exception)])
            self.assertNotIn(HttpSample.SECRET_PART, printed)
            self.assertNotIn(HttpSample.SECRET_PART, str(raised.exception.__cause__))

    def test_answers_that_are_not_a_json_object_are_refused(self) -> None:
        for data in (HttpSample.NOT_JSON, HttpSample.LIST_JSON):
            client, _ = self.client(data)
            with self.subTest(data=data), self.assertRaises(PermanentIntegrationError):
                client.get_json(HttpSample.URL)

    def test_empty_answer_is_an_empty_object(self) -> None:
        client, _ = self.client(bytes())
        self.assertEqual({}, client.post_json(HttpSample.URL, {}))

    def test_voice_note_download_is_capped_and_https_only(self) -> None:
        client, _ = self.client(SampleValue.AUDIO_BYTES)
        self.assertEqual(SampleValue.AUDIO_BYTES, client.get_audio(HttpSample.URL, len(SampleValue.AUDIO_BYTES)))
        with self.assertRaises(PermanentIntegrationError):
            client.get_audio(HttpSample.PLAIN_HTTP_URL, None)

    def test_too_big_voice_notes_are_refused_by_stated_or_real_size(self) -> None:
        client, opener = self.client(SampleValue.AUDIO_BYTES)
        with self.assertRaises(AudioTooLongError):
            client.get_audio(HttpSample.URL, Limit.MAX_AUDIO_BYTES + 1)
        self.assertEqual([], opener.requests)
        client, _ = self.client(bytes(Limit.MAX_AUDIO_BYTES + 1))
        with self.assertRaises(AudioTooLongError):
            client.get_audio(HttpSample.URL, None)
