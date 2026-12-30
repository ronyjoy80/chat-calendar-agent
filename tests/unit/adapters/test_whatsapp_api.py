"""Calls to Meta's Graph API: the HTTP client, the message bodies, and the Messenger built on them."""

from __future__ import annotations

import io
import unittest
from email.message import Message
from urllib.error import HTTPError, URLError

from agent.adapters.whatsapp.graph_client import GraphHttpClient
from agent.adapters.whatsapp.messenger import WhatsAppMessenger
from agent.adapters.whatsapp.payloads import GraphMessageBuilder
from agent.constants.gemini import MimeType
from agent.constants.http import ContentType, HttpHeader, HttpMethod, HttpStatus
from agent.constants.limits import Limit
from agent.constants.replies import ButtonLabel, Emoji, ReplyText
from agent.constants.whatsapp import GraphApi, WhatsAppField, WhatsAppMessageType, WhatsAppValue
from agent.core.config import WhatsAppApiSettings
from agent.core.errors import (
    AudioTooLongError,
    PermanentIntegrationError,
    ResponseTooLargeError,
    TransientIntegrationError,
)
from agent.domain.models import ReplyButton
from tests.constants.adapters import GraphSample
from tests.constants.values import SampleText, SampleValue
from tests.support.doubles import FakeGraph, FakeOpener, NoSleep


class GraphHttpClientTest(unittest.TestCase):
    """GraphHttpClient authorises calls and sorts failures into retry or give up."""

    def setUp(self) -> None:
        self.settings = WhatsAppApiSettings(SampleValue.ACCESS_TOKEN, SampleValue.PHONE_NUMBER_ID, SampleValue.GRAPH_VERSION)

    def client(self, *outcomes: bytes | BaseException) -> tuple[GraphHttpClient, FakeOpener]:
        opener = FakeOpener(*outcomes)
        return GraphHttpClient(self.settings, opener=opener), opener  # type: ignore[arg-type]

    def http_error(self, code: int) -> HTTPError:
        return HTTPError(GraphSample.URL, code, GraphSample.ERROR_REASON, Message(), io.BytesIO(GraphSample.ERROR_DETAIL))

    def test_post_sends_json_with_the_token(self) -> None:
        client, opener = self.client(GraphSample.OK_JSON)
        answer = client.post_json(GraphSample.PATH, {WhatsAppField.TO: SampleValue.SENDER})
        request = opener.requests[0]
        self.assertEqual(GraphSample.URL, request.full_url)
        self.assertEqual(HttpMethod.POST, request.get_method())
        self.assertEqual(GraphSample.BEARER, request.get_header(HttpHeader.AUTHORIZATION))
        self.assertEqual(ContentType.JSON, request.get_header(HttpHeader.CONTENT_TYPE.capitalize()))
        self.assertIn(SampleValue.SENDER.encode(), request.data)
        self.assertIn(WhatsAppField.MESSAGES, answer)

    def test_rate_limit_and_server_errors_are_retried_then_passed_on(self) -> None:
        for code in (HttpStatus.TOO_MANY_REQUESTS, HttpStatus.SERVICE_UNAVAILABLE):
            client, opener = self.client(self.http_error(code))
            with self.subTest(code=code), NoSleep(), self.assertLogs(), self.assertRaises(TransientIntegrationError):
                client.get_json(GraphSample.PATH)
            self.assertEqual(Limit.RETRY_ATTEMPTS, len(opener.requests))

    def test_a_retry_that_works_returns_the_answer(self) -> None:
        client, _ = self.client(self.http_error(HttpStatus.SERVICE_UNAVAILABLE), GraphSample.OK_JSON)
        with NoSleep(), self.assertLogs():
            self.assertIn(WhatsAppField.MESSAGES, client.get_json(GraphSample.PATH))

    def test_other_client_errors_are_not_retried(self) -> None:
        client, opener = self.client(self.http_error(HttpStatus.BAD_REQUEST))
        with self.assertRaises(PermanentIntegrationError) as raised:
            client.post_json(GraphSample.PATH, {})
        self.assertEqual(1, len(opener.requests))
        self.assertIn(str(HttpStatus.BAD_REQUEST), str(raised.exception))

    def test_network_failure_is_passing(self) -> None:
        client, _ = self.client(URLError(GraphSample.NETWORK_DOWN))
        with NoSleep(), self.assertLogs(), self.assertRaises(TransientIntegrationError):
            client.get_json(GraphSample.PATH)

    def test_answers_that_are_not_a_json_object_are_refused(self) -> None:
        for data in (GraphSample.NOT_JSON, GraphSample.LIST_JSON):
            client, _ = self.client(data)
            with self.subTest(data=data), self.assertRaises(PermanentIntegrationError):
                client.get_json(GraphSample.PATH)

    def test_empty_answer_is_an_empty_object(self) -> None:
        client, _ = self.client(bytes())
        self.assertEqual({}, client.post_json(GraphSample.PATH, {}))

    def test_download_is_capped_and_https_only(self) -> None:
        client, _ = self.client(SampleValue.AUDIO_BYTES)
        self.assertEqual(SampleValue.AUDIO_BYTES, client.get_bytes(GraphSample.MEDIA_URL, len(SampleValue.AUDIO_BYTES)))
        with self.assertRaises(ResponseTooLargeError):
            client.get_bytes(GraphSample.MEDIA_URL, len(SampleValue.AUDIO_BYTES) - 1)
        with self.assertRaises(PermanentIntegrationError):
            client.get_bytes(GraphSample.PLAIN_HTTP_URL, Limit.MAX_AUDIO_BYTES)


class GraphMessageBuilderTest(unittest.TestCase):
    """GraphMessageBuilder writes the JSON WhatsApp expects."""

    def setUp(self) -> None:
        self.builder = GraphMessageBuilder()

    def test_text_reply(self) -> None:
        body = self.builder.text(SampleValue.SENDER, SampleText.MESSAGE)
        self.assertEqual(WhatsAppValue.PRODUCT, body[WhatsAppField.MESSAGING_PRODUCT])
        self.assertEqual(SampleValue.SENDER, body[WhatsAppField.TO])
        self.assertEqual(WhatsAppMessageType.TEXT, body[WhatsAppField.TYPE])
        self.assertEqual(SampleText.MESSAGE, body[WhatsAppField.TEXT][WhatsAppField.BODY])

    def test_up_to_three_short_answers_are_reply_buttons(self) -> None:
        buttons = [ReplyButton(SampleValue.MESSAGE_ID, ButtonLabel.YES), ReplyButton(SampleValue.OTHER_MESSAGE_ID, ButtonLabel.NO)]
        body = self.builder.buttons(SampleValue.SENDER, SampleText.MESSAGE, buttons)
        interactive = body[WhatsAppField.INTERACTIVE]
        sent = interactive[WhatsAppField.ACTION][WhatsAppField.BUTTONS]
        self.assertEqual(WhatsAppValue.INTERACTIVE_BUTTON, interactive[WhatsAppField.TYPE])
        self.assertEqual(SampleText.MESSAGE, interactive[WhatsAppField.BODY][WhatsAppField.TEXT])
        self.assertEqual([SampleValue.MESSAGE_ID, SampleValue.OTHER_MESSAGE_ID], [b[WhatsAppField.REPLY][WhatsAppField.ID] for b in sent])
        self.assertEqual([ButtonLabel.YES, ButtonLabel.NO], [b[WhatsAppField.REPLY][WhatsAppField.TITLE] for b in sent])

    def test_long_or_many_answers_become_a_list(self) -> None:
        many = [ReplyButton(str(number), ButtonLabel.YES) for number in range(Limit.MAX_LIST_ROWS + 2)]
        long = [ReplyButton(SampleValue.MESSAGE_ID, SampleText.LONG_OPTION)]
        for buttons in (many, long):
            with self.subTest(count=len(buttons)):
                interactive = self.builder.buttons(SampleValue.SENDER, SampleText.MESSAGE, buttons)[WhatsAppField.INTERACTIVE]
                action = interactive[WhatsAppField.ACTION]
                rows = action[WhatsAppField.SECTIONS][0][WhatsAppField.ROWS]
                self.assertEqual(WhatsAppValue.INTERACTIVE_LIST, interactive[WhatsAppField.TYPE])
                self.assertEqual(ButtonLabel.CHOOSE, action[WhatsAppField.BUTTON])
                self.assertEqual(min(len(buttons), Limit.MAX_LIST_ROWS), len(rows))
                self.assertTrue(all(len(row[WhatsAppField.TITLE]) <= Limit.ROW_TITLE_CHARS for row in rows))

    def test_a_long_answer_is_shown_whole_under_its_cut_title(self) -> None:
        buttons = [ReplyButton(SampleValue.MESSAGE_ID, SampleText.LONG_OPTION)]
        interactive = self.builder.buttons(SampleValue.SENDER, SampleText.MESSAGE, buttons)[WhatsAppField.INTERACTIVE]
        row = interactive[WhatsAppField.ACTION][WhatsAppField.SECTIONS][0][WhatsAppField.ROWS][0]
        self.assertEqual(SampleValue.MESSAGE_ID, row[WhatsAppField.ID])
        self.assertTrue(row[WhatsAppField.TITLE].endswith(ReplyText.ELLIPSIS))
        self.assertEqual(SampleText.LONG_OPTION, row[WhatsAppField.DESCRIPTION])

    def test_reaction_and_read_receipt(self) -> None:
        reaction = self.builder.reaction(SampleValue.SENDER, SampleValue.MESSAGE_ID, Emoji.DONE)
        self.assertEqual(Emoji.DONE, reaction[WhatsAppField.REACTION][WhatsAppField.EMOJI])
        receipt = self.builder.read_receipt(SampleValue.MESSAGE_ID)
        self.assertEqual(WhatsAppValue.STATUS_READ, receipt[WhatsAppField.STATUS])
        self.assertEqual(SampleValue.MESSAGE_ID, receipt[WhatsAppField.MESSAGE_ID])

    def test_long_replies_are_cut_with_an_ellipsis(self) -> None:
        fitted = self.builder.fit(GraphSample.LONG_REPLY_CHARACTER * (Limit.MAX_REPLY_CHARS + 5))
        self.assertEqual(Limit.MAX_REPLY_CHARS, len(fitted))
        self.assertTrue(fitted.endswith(ReplyText.ELLIPSIS))
        self.assertEqual(SampleText.MESSAGE, self.builder.fit(SampleText.MESSAGE))


class WhatsAppMessengerTest(unittest.TestCase):
    """WhatsAppMessenger sends through the bot's number and downloads voice notes safely."""

    def messenger(self, graph: FakeGraph) -> WhatsAppMessenger:
        return WhatsAppMessenger(graph, GraphMessageBuilder(), SampleValue.PHONE_NUMBER_ID)  # type: ignore[arg-type]

    def media(self, **changes: object) -> dict[str, object]:
        meta: dict[str, object] = {
            WhatsAppField.URL: GraphSample.MEDIA_URL,
            WhatsAppField.MIME_TYPE: SampleValue.MIME_OGG_WITH_CODEC,
            WhatsAppField.FILE_SIZE: len(SampleValue.AUDIO_BYTES),
        }
        meta.update(changes)
        return meta

    def test_voice_note_download_keeps_the_bare_mime_type(self) -> None:
        graph = FakeGraph(self.media(), SampleValue.AUDIO_BYTES)
        with self.assertLogs():
            clip = self.messenger(graph).download_media(SampleValue.MEDIA_ID)
        self.assertEqual([GraphApi.MEDIA_PATH.format(media_id=SampleValue.MEDIA_ID)], graph.lookups)
        self.assertEqual(SampleValue.AUDIO_BYTES, clip.data)
        self.assertEqual(SampleValue.MIME_OGG, clip.mime_type)

    def test_missing_mime_type_defaults_to_ogg(self) -> None:
        graph = FakeGraph(self.media(**{WhatsAppField.MIME_TYPE: None}), SampleValue.AUDIO_BYTES)
        with self.assertLogs():
            self.assertEqual(MimeType.OGG, self.messenger(graph).download_media(SampleValue.MEDIA_ID).mime_type)

    def test_too_big_voice_notes_are_refused(self) -> None:
        for graph in (
            FakeGraph(self.media(**{WhatsAppField.FILE_SIZE: Limit.MAX_AUDIO_BYTES + 1})),
            FakeGraph(self.media(), bytes_error=ResponseTooLargeError(SampleValue.MEDIA_ID)),
        ):
            with self.subTest(meta=graph.meta), self.assertLogs(), self.assertRaises(AudioTooLongError):
                self.messenger(graph).download_media(SampleValue.MEDIA_ID)

    def test_missing_media_address_is_permanent(self) -> None:
        graph = FakeGraph(self.media(**{WhatsAppField.URL: None}))
        with self.assertLogs(), self.assertRaises(PermanentIntegrationError):
            self.messenger(graph).download_media(SampleValue.MEDIA_ID)

    def test_replies_reactions_and_receipts_go_to_the_messages_path(self) -> None:
        graph = FakeGraph()
        messenger = self.messenger(graph)
        with self.assertLogs():
            messenger.send_text(SampleValue.SENDER, SampleText.MESSAGE)
            messenger.send_buttons(SampleValue.SENDER, SampleText.MESSAGE, [ReplyButton(SampleValue.MESSAGE_ID, ButtonLabel.UNDO)])
            messenger.react(SampleValue.SENDER, SampleValue.MESSAGE_ID, Emoji.DONE)
        messenger.mark_read(SampleValue.MESSAGE_ID)
        self.assertEqual({GraphSample.PATH}, {path for path, _ in graph.posts})
        kinds = [body.get(WhatsAppField.TYPE, WhatsAppValue.STATUS_READ) for _, body in graph.posts]
        expected = [WhatsAppMessageType.TEXT, WhatsAppMessageType.INTERACTIVE, WhatsAppMessageType.REACTION]
        self.assertEqual(expected + [WhatsAppValue.STATUS_READ], kinds)
