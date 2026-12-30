"""Meta's webhook JSON becomes InboundMessages; status updates are only counted."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from agent.adapters.whatsapp.webhook_parser import WebhookPayloadParser
from agent.constants.categories import MessageKind
from agent.constants.http import HttpStatus
from agent.constants.whatsapp import WhatsAppField, WhatsAppMessageType
from agent.core.errors import WebhookRejected
from agent.domain.models import InboundMessage
from tests.constants.paths import FixtureName, FixtureValue
from tests.constants.values import SampleText, SampleValue
from tests.constants.webhook import WebhookSample
from tests.support.payloads import WebhookPayloadBuilder
from tests.support.requests import FixtureLoader


class WebhookPayloadParserTest(unittest.TestCase):
    """WebhookPayloadParser reads every fixture and survives odd payloads."""

    def setUp(self) -> None:
        self.parser = WebhookPayloadParser()
        self.fixtures = FixtureLoader()
        self.payloads = WebhookPayloadBuilder()

    def only_message(self, name: str) -> InboundMessage:
        batch = self.parser.parse(self.fixtures.load(name))
        self.assertEqual(1, len(batch.messages))
        return batch.messages[0]

    def test_text_message(self) -> None:
        message = self.only_message(FixtureName.TEXT)
        self.assertEqual(MessageKind.TEXT, message.kind)
        self.assertEqual(SampleValue.MESSAGE_ID, message.message_id)
        self.assertEqual(SampleValue.SENDER, message.sender)
        self.assertEqual(SampleText.MESSAGE, message.text)
        self.assertEqual(datetime.fromtimestamp(FixtureValue.TIMESTAMP, tz=timezone.utc), message.received_at)
        self.assertFalse(message.forwarded)

    def test_voice_note(self) -> None:
        message = self.only_message(FixtureName.VOICE)
        self.assertEqual(MessageKind.AUDIO, message.kind)
        self.assertEqual(SampleValue.MEDIA_ID, message.media_id)
        self.assertEqual(FixtureValue.MIME_WITH_CODEC, message.media_mime)
        self.assertIsNone(message.text)

    def test_undo_button_tap(self) -> None:
        message = self.only_message(FixtureName.UNDO)
        self.assertEqual(MessageKind.BUTTON_REPLY, message.kind)
        self.assertEqual(FixtureValue.UNDO_BUTTON, message.button_id)

    def test_yes_button_and_list_pick_are_taps(self) -> None:
        for name, button_id in ((FixtureName.YES, FixtureValue.YES_BUTTON), (FixtureName.PICK, FixtureValue.PICK_ROW)):
            with self.subTest(name=name):
                message = self.only_message(name)
                self.assertEqual(MessageKind.BUTTON_REPLY, message.kind)
                self.assertEqual(button_id, message.button_id)

    def test_image_is_unsupported(self) -> None:
        message = self.only_message(FixtureName.IMAGE)
        self.assertEqual(MessageKind.UNSUPPORTED, message.kind)
        self.assertEqual(FixtureValue.IMAGE_ID, message.message_id)

    def test_forwarded_message_is_marked(self) -> None:
        message = self.only_message(FixtureName.FORWARDED)
        self.assertTrue(message.forwarded)
        self.assertEqual(MessageKind.TEXT, message.kind)

    def test_status_updates_are_counted_not_returned(self) -> None:
        batch = self.parser.parse(self.fixtures.load(FixtureName.STATUS))
        self.assertEqual((), batch.messages)
        self.assertEqual(2, batch.status_updates)
        self.assertEqual((), batch.failures)

    def test_failed_delivery_keeps_the_reason_only(self) -> None:
        batch = self.parser.parse(self.fixtures.load(FixtureName.FAILED))
        self.assertEqual(2, batch.status_updates)
        self.assertEqual(1, len(batch.failures))
        failure = batch.failures[0]
        expected = (FixtureValue.FAILED_CODE, FixtureValue.FAILED_TITLE, FixtureValue.FAILED_DETAILS)
        self.assertEqual(expected, (failure.code, failure.title, failure.details))
        self.assertNotIn(SampleValue.SENDER, repr(failure))

    def test_several_messages_and_other_fields(self) -> None:
        batch = self.parser.parse(self.fixtures.load(FixtureName.TWO_MESSAGES))
        self.assertEqual(
            [SampleValue.MESSAGE_ID, FixtureValue.STRANGER_ID], [message.message_id for message in batch.messages]
        )
        self.assertEqual(1, batch.status_updates)

    def test_other_objects_are_ignored(self) -> None:
        batch = self.parser.parse(WebhookSample.OTHER_OBJECT)
        self.assertEqual((), batch.messages)
        self.assertEqual(0, batch.status_updates)

    def test_body_that_is_not_json_is_a_bad_request(self) -> None:
        with self.assertRaises(WebhookRejected) as raised:
            self.parser.parse(WebhookSample.NOT_JSON)
        self.assertEqual(HttpStatus.BAD_REQUEST, raised.exception.status)

    def test_messages_without_id_or_sender_are_skipped(self) -> None:
        body = self.payloads.wrap(
            self.payloads.message(**{WhatsAppField.ID: None}),
            self.payloads.message(**{WhatsAppField.FROM: None}),
            SampleText.MESSAGE,
        )
        self.assertEqual((), self.parser.parse(body).messages)

    def test_empty_content_becomes_unsupported(self) -> None:
        body = self.payloads.wrap(
            self.payloads.message(WhatsAppMessageType.TEXT, **{WhatsAppField.TEXT: {WhatsAppField.BODY: SampleValue.BLANK}}),
            self.payloads.message(WhatsAppMessageType.AUDIO, **{WhatsAppField.AUDIO: {}}),
            self.payloads.message(WhatsAppMessageType.INTERACTIVE, **{WhatsAppField.INTERACTIVE: {}}),
            self.payloads.message(WebhookSample.IMAGE_TYPE),
        )
        kinds = [message.kind for message in self.parser.parse(body).messages]
        self.assertEqual([MessageKind.UNSUPPORTED] * 4, kinds)

    def test_unreadable_timestamp_falls_back_to_now(self) -> None:
        body = self.payloads.wrap(
            self.payloads.message(
                **{WhatsAppField.TIMESTAMP: WebhookSample.BAD_TIMESTAMP, WhatsAppField.TEXT: {WhatsAppField.BODY: SampleText.MESSAGE}}
            )
        )
        before = datetime.now(timezone.utc)
        message = self.parser.parse(body).messages[0]
        self.assertGreaterEqual(message.received_at, before)
