"""Calls to Telegram's Bot API: the client, the parameters, and the Messenger built on them."""

from __future__ import annotations

import io
import unittest
from email.message import Message
from urllib.error import HTTPError

from agent.adapters.telegram.bot_client import TelegramBotClient
from agent.adapters.telegram.ids import TelegramMessageRef
from agent.adapters.telegram.messenger import TelegramMessenger
from agent.adapters.telegram.payloads import TelegramMessageBuilder
from agent.constants.http import HttpStatus
from agent.constants.limits import Limit
from agent.constants.replies import ButtonLabel, Emoji
from agent.constants.telegram import TelegramField, TelegramMethod, TelegramReaction
from agent.core.config import TelegramApiSettings
from agent.core.errors import PermanentIntegrationError, TransientIntegrationError
from agent.domain.models import AudioClip, ReplyButton
from tests.constants.adapters import HttpSample
from tests.constants.telegram import TelegramSample
from tests.constants.values import SampleText, SampleValue
from tests.support.doubles import FakeBot, FakeOpener, NoSleep


class TelegramBotClientTest(unittest.TestCase):
    """TelegramBotClient unwraps Telegram's answers and keeps the token out of its errors."""

    def client(self, *outcomes: bytes | BaseException) -> tuple[TelegramBotClient, FakeOpener]:
        opener = FakeOpener(*outcomes)
        return TelegramBotClient(TelegramApiSettings(TelegramSample.BOT_TOKEN), opener), opener  # type: ignore[arg-type]

    def test_a_call_returns_the_result(self) -> None:
        client, opener = self.client(TelegramSample.OK_JSON)
        result = client.call(TelegramMethod.SEND_MESSAGE, {TelegramField.CHAT_ID: TelegramSample.USER_ID})
        self.assertIn(TelegramField.MESSAGE_ID, result)
        self.assertEqual(TelegramSample.METHOD_URL, opener.requests[0].full_url)

    def test_refusals_say_why_without_the_token(self) -> None:
        refused = HTTPError(
            TelegramSample.METHOD_URL,
            HttpStatus.BAD_REQUEST,
            HttpSample.ERROR_REASON,
            Message(),
            io.BytesIO(TelegramSample.REFUSED_JSON),
        )
        for outcome in (refused, TelegramSample.REFUSED_JSON):
            client, _ = self.client(outcome)
            with self.subTest(outcome=outcome), self.assertRaises(PermanentIntegrationError) as raised:
                client.call(TelegramMethod.SEND_MESSAGE, {})
            self.assertIn(TelegramSample.REFUSED_TEXT, str(raised.exception))
            self.assertNotIn(TelegramSample.TOKEN_SECRET_PART, str(raised.exception))

    def test_a_busy_telegram_is_tried_again_without_logging_the_token(self) -> None:
        busy = HTTPError(TelegramSample.METHOD_URL, HttpStatus.TOO_MANY_REQUESTS, HttpSample.ERROR_REASON, Message(), None)
        client, opener = self.client(busy)
        with NoSleep(), self.assertLogs() as logs, self.assertRaises(TransientIntegrationError):
            client.call(TelegramMethod.SEND_MESSAGE, {})
        self.assertEqual(Limit.RETRY_ATTEMPTS, len(opener.requests))
        self.assertFalse(any(TelegramSample.TOKEN_SECRET_PART in line for line in logs.output))

    def test_voice_notes_come_from_the_file_address(self) -> None:
        client, opener = self.client(SampleValue.AUDIO_BYTES)
        self.assertEqual(SampleValue.AUDIO_BYTES, client.get_audio(TelegramSample.FILE_PATH, None))
        client.get_audio(TelegramSample.MUSIC_PATH, None)
        self.assertEqual(
            [TelegramSample.FILE_URL, TelegramSample.FILE_URL_QUOTED], [request.full_url for request in opener.requests]
        )


class TelegramMessageBuilderTest(unittest.TestCase):
    """TelegramMessageBuilder writes the parameters Telegram expects."""

    def setUp(self) -> None:
        self.builder = TelegramMessageBuilder()

    def rows(self, buttons: list[ReplyButton]) -> list[list[dict[str, str]]]:
        body = self.builder.buttons(TelegramSample.USER_ID, SampleText.MESSAGE, buttons)
        return body[TelegramField.REPLY_MARKUP][TelegramField.INLINE_KEYBOARD]

    def test_long_replies_are_cut_to_telegrams_limit(self) -> None:
        body = self.builder.text(
            TelegramSample.USER_ID, HttpSample.LONG_REPLY_CHARACTER * (Limit.TELEGRAM_REPLY_CHARS + 5)
        )
        self.assertEqual(Limit.TELEGRAM_REPLY_CHARS, len(body[TelegramField.TEXT]))

    def test_a_few_short_answers_sit_side_by_side(self) -> None:
        rows = self.rows([ReplyButton(SampleValue.MESSAGE_ID, ButtonLabel.YES), ReplyButton(SampleValue.EVENT_ID, ButtonLabel.NO)])
        self.assertEqual([[ButtonLabel.YES, ButtonLabel.NO]], [[key[TelegramField.TEXT] for key in row] for row in rows])
        self.assertEqual(SampleValue.MESSAGE_ID, rows[0][0][TelegramField.CALLBACK_DATA])

    def test_long_or_many_answers_get_a_line_each_in_full(self) -> None:
        long = [ReplyButton(SampleValue.MESSAGE_ID, SampleText.LONG_OPTION), ReplyButton(SampleValue.EVENT_ID, ButtonLabel.NO)]
        many = [ReplyButton(str(number), ButtonLabel.YES) for number in range(Limit.MAX_OPTIONS)]
        for buttons in (long, many):
            with self.subTest(count=len(buttons)):
                rows = self.rows(buttons)
                self.assertEqual([1] * len(buttons), [len(row) for row in rows])
                self.assertEqual(buttons[0].title, rows[0][0][TelegramField.TEXT])

    def test_reactions_telegram_refuses_get_a_stand_in(self) -> None:
        ref = TelegramMessageRef(TelegramSample.USER_ID, TelegramSample.MESSAGE_NUMBER)
        for emoji, shown in (
            (Emoji.DONE, TelegramReaction.STAND_INS[Emoji.DONE]),
            (Emoji.FAILED, TelegramReaction.STAND_INS[Emoji.FAILED]),
            (Emoji.NO_ACTION, Emoji.NO_ACTION),
        ):
            with self.subTest(emoji=emoji):
                reaction = self.builder.reaction(ref, emoji)[TelegramField.REACTION]
                self.assertEqual([shown], [part[TelegramField.EMOJI] for part in reaction])


class TelegramMessengerTest(unittest.TestCase):
    """TelegramMessenger answers in the right chat, and a refused courtesy never stops the work."""

    def messenger(self, bot: FakeBot) -> TelegramMessenger:
        return TelegramMessenger(bot, TelegramMessageBuilder())  # type: ignore[arg-type]

    def file(self, path: str | None) -> dict[str, dict[str, object]]:
        details = {TelegramField.FILE_PATH: path, TelegramField.FILE_SIZE: len(SampleValue.AUDIO_BYTES)}
        return {TelegramMethod.GET_FILE: details}

    def test_voice_note_download(self) -> None:
        for path, mime_type in (
            (TelegramSample.FILE_PATH, SampleValue.MIME_OGG),
            (TelegramSample.MUSIC_PATH, TelegramSample.MUSIC_MIME),
            (TelegramSample.NO_SUFFIX_PATH, SampleValue.MIME_OGG),
        ):
            bot = FakeBot(self.file(path), SampleValue.AUDIO_BYTES)
            with self.subTest(path=path), self.assertLogs():
                clip = self.messenger(bot).download_media(TelegramSample.MEDIA_ID)
                self.assertEqual(AudioClip(SampleValue.AUDIO_BYTES, mime_type), clip)
                self.assertEqual([{TelegramField.FILE_ID: TelegramSample.FILE_ID}], bot.sent(TelegramMethod.GET_FILE))
                self.assertEqual([(path, len(SampleValue.AUDIO_BYTES))], bot.downloads)

    def test_a_voice_note_without_an_address_is_a_final_failure(self) -> None:
        for results in (self.file(None), {}):
            with self.subTest(results=results), self.assertLogs(), self.assertRaises(PermanentIntegrationError):
                self.messenger(FakeBot(results)).download_media(TelegramSample.MEDIA_ID)

    def test_replies_go_to_the_senders_chat(self) -> None:
        bot = FakeBot()
        messenger = self.messenger(bot)
        with self.assertLogs():
            messenger.send_text(TelegramSample.SENDER, SampleText.MESSAGE)
            messenger.send_buttons(
                TelegramSample.SENDER, SampleText.MESSAGE, [ReplyButton(TelegramSample.YES_BUTTON, ButtonLabel.YES)]
            )
        sent = bot.sent(TelegramMethod.SEND_MESSAGE)
        self.assertEqual([TelegramSample.USER_ID] * 2, [body[TelegramField.CHAT_ID] for body in sent])
        self.assertEqual([False, True], [TelegramField.REPLY_MARKUP in body for body in sent])

    def test_a_message_gets_typing_and_a_tap_is_also_tidied_up(self) -> None:
        bot = FakeBot()
        self.messenger(bot).mark_read(TelegramSample.MESSAGE_ID)
        self.assertEqual([TelegramMethod.SEND_CHAT_ACTION], [method for method, _ in bot.calls])
        bot = FakeBot()
        self.messenger(bot).mark_read(TelegramSample.TAP_ID)
        self.assertEqual(
            [TelegramMethod.ANSWER_CALLBACK, TelegramMethod.EDIT_BUTTONS, TelegramMethod.SEND_CHAT_ACTION],
            [method for method, _ in bot.calls],
        )
        self.assertEqual(
            [{TelegramField.CALLBACK_QUERY_ID: TelegramSample.CALLBACK_ID}], bot.sent(TelegramMethod.ANSWER_CALLBACK)
        )
        edited = bot.sent(TelegramMethod.EDIT_BUTTONS)[0]
        self.assertEqual(TelegramSample.TAPPED_MESSAGE, edited[TelegramField.MESSAGE_ID])
        self.assertEqual([], edited[TelegramField.REPLY_MARKUP][TelegramField.INLINE_KEYBOARD])

    def test_refused_courtesies_are_logged_and_the_rest_still_happens(self) -> None:
        refused = PermanentIntegrationError(TelegramSample.REFUSED_TEXT)
        bot = FakeBot(errors={TelegramMethod.ANSWER_CALLBACK: refused, TelegramMethod.SET_REACTION: refused})
        messenger = self.messenger(bot)
        with self.assertLogs() as logs:
            messenger.mark_read(TelegramSample.TAP_ID)
            messenger.react(TelegramSample.SENDER, TelegramSample.MESSAGE_ID, Emoji.DONE)
        self.assertEqual(2, len(logs.output))
        self.assertEqual(1, len(bot.sent(TelegramMethod.SEND_CHAT_ACTION)))
