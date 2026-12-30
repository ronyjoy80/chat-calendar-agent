"""Telegram's updates become InboundMessages; groups, edits and odd updates do not."""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone

from agent.adapters.telegram.ids import TelegramId, TelegramMessageRef
from agent.adapters.telegram.update_parser import TelegramUpdateParser
from agent.constants.buttons import ButtonId
from agent.constants.categories import MessageKind
from agent.constants.http import HttpStatus
from agent.constants.limits import Limit
from agent.constants.telegram import TelegramField
from agent.core.errors import PermanentIntegrationError, WebhookRejected
from agent.domain.models import InboundMessage
from tests.constants.paths import FixtureName, FixtureValue
from tests.constants.telegram import TelegramSample
from tests.constants.values import SampleText, SampleValue
from tests.constants.webhook import WebhookSample
from tests.support.requests import FixtureLoader


class TelegramUpdateParserTest(unittest.TestCase):
    """TelegramUpdateParser on saved sample updates."""

    def setUp(self) -> None:
        self.parser = TelegramUpdateParser()
        self.fixtures = FixtureLoader()

    def parse(self, name: str) -> InboundMessage:
        batch = self.parser.parse(self.fixtures.load(name))
        self.assertEqual((1, 0), (len(batch.messages), batch.status_updates))
        return batch.messages[0]

    def test_text_message(self) -> None:
        expected = InboundMessage(
            message_id=TelegramSample.MESSAGE_ID,
            sender=TelegramSample.SENDER,
            kind=MessageKind.TEXT,
            received_at=datetime.fromtimestamp(FixtureValue.TIMESTAMP, tz=timezone.utc),
            text=SampleText.MESSAGE,
        )
        self.assertEqual(expected, self.parse(FixtureName.TELEGRAM_TEXT))

    def test_voice_note(self) -> None:
        message = self.parse(FixtureName.TELEGRAM_VOICE)
        self.assertEqual(
            (MessageKind.AUDIO, TelegramSample.MEDIA_ID, SampleValue.MIME_OGG),
            (message.kind, message.media_id, message.media_mime),
        )

    def test_forwarded_message_is_marked(self) -> None:
        self.assertTrue(self.parse(FixtureName.TELEGRAM_FORWARDED).forwarded)
        self.assertFalse(self.parse(FixtureName.TELEGRAM_TEXT).forwarded)

    def test_photo_is_unsupported_even_with_a_caption(self) -> None:
        self.assertEqual(MessageKind.UNSUPPORTED, self.parse(FixtureName.TELEGRAM_PHOTO).kind)

    def test_start_and_help_ask_for_the_welcome(self) -> None:
        self.assertEqual(MessageKind.WELCOME, self.parse(FixtureName.TELEGRAM_START).kind)
        update = json.loads(self.fixtures.load(FixtureName.TELEGRAM_TEXT))
        for text, kind in ((TelegramSample.HELP, MessageKind.WELCOME), (TelegramSample.STARTLED, MessageKind.TEXT)):
            update[TelegramField.MESSAGE][TelegramField.TEXT] = text
            with self.subTest(text=text):
                message = self.parser.message(update)
                self.assertEqual(kind, message.kind if message else None)

    def test_tap_carries_the_button_the_person_and_its_own_id(self) -> None:
        message = self.parse(FixtureName.TELEGRAM_YES_TAP)
        self.assertEqual(
            (TelegramSample.TAP_ID, TelegramSample.SENDER, MessageKind.BUTTON_REPLY, TelegramSample.YES_BUTTON),
            (message.message_id, message.sender, message.kind, message.button_id),
        )

    def test_group_messages_edits_and_odd_updates_hold_no_message(self) -> None:
        for body in (self.fixtures.load(FixtureName.TELEGRAM_GROUP), *TelegramSample.NOT_AN_UPDATE):
            with self.subTest(body=body):
                self.assertEqual((), self.parser.parse(body).messages)

    def test_a_body_that_is_not_json_is_refused(self) -> None:
        for body in (WebhookSample.NOT_JSON, SampleText.INVALID_UTF8):
            with self.subTest(body=body), self.assertRaises(WebhookRejected) as raised:
                self.parser.parse(body)
            self.assertEqual(HttpStatus.BAD_REQUEST, raised.exception.status)


class TelegramIdTest(unittest.TestCase):
    """TelegramId turns Telegram's numbers into the agent's ids and back."""

    def test_ids_go_there_and_back(self) -> None:
        message = TelegramMessageRef(TelegramSample.USER_ID, TelegramSample.MESSAGE_NUMBER)
        tap = TelegramMessageRef(TelegramSample.USER_ID, TelegramSample.TAPPED_MESSAGE, TelegramSample.CALLBACK_ID)
        self.assertEqual(TelegramSample.MESSAGE_ID, TelegramId.of_message(message))
        self.assertEqual(TelegramSample.TAP_ID, TelegramId.of_message(tap))
        self.assertEqual(message, TelegramId.message(TelegramSample.MESSAGE_ID))
        self.assertEqual(tap, TelegramId.message(TelegramSample.TAP_ID))
        self.assertEqual(TelegramSample.USER_ID, TelegramId.chat(TelegramSample.SENDER))
        self.assertEqual(TelegramSample.FILE_ID, TelegramId.value(TelegramSample.MEDIA_ID))

    def test_broken_ids_are_a_final_failure(self) -> None:
        for identifier in TelegramSample.BROKEN_IDS:
            with self.subTest(identifier=identifier), self.assertRaises(PermanentIntegrationError):
                TelegramId.message(identifier)

    def test_the_longest_button_fits_in_what_telegram_allows(self) -> None:
        # The longest one: picking an answer to a question that itself came from a tap.
        longest = TelegramId.of_message(
            TelegramMessageRef(
                TelegramSample.LARGEST_USER_ID, TelegramSample.LARGEST_MESSAGE_NUMBER, TelegramSample.LONGEST_CALLBACK_ID
            )
        )
        for button in (
            ButtonId.PICK.format(longest, Limit.MAX_OPTIONS - 1),
            ButtonId.YES.format(longest),
            ButtonId.UNDO.format(longest),
        ):
            with self.subTest(button=button):
                self.assertLessEqual(len(button.encode()), TelegramSample.LONGEST_BUTTON_BYTES)
