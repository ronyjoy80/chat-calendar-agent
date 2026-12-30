"""A whole Telegram conversation, from Telegram's updates to the calendar and back, with only Telegram and Google faked."""

from __future__ import annotations

import json
import unittest

from agent.adapters.telegram.messenger import TelegramMessenger
from agent.adapters.telegram.payloads import TelegramMessageBuilder
from agent.constants.channels import ChannelName
from agent.constants.http import HttpStatus
from agent.constants.replies import ReplyText
from agent.constants.telegram import TelegramField, TelegramMethod
from agent.domain.models import ExtractionResult
from tests.constants.paths import FixtureName
from tests.constants.telegram import TelegramSample
from tests.constants.values import SampleText, SampleValue
from tests.constants.webhook import WebhookSample
from tests.support.doubles import FakeBot
from tests.support.harness import WebhookHarness, WorkerHarness
from tests.support.requests import FixtureLoader, RequestFactory
from tests.support.samples import SampleData


class TelegramConversation:
    """You and the bot: updates go through the webhook, the queue format and the worker; replies are recorded."""

    def __init__(self, *results: ExtractionResult) -> None:
        self.bot = FakeBot(
            {TelegramMethod.GET_FILE: {TelegramField.FILE_PATH: TelegramSample.FILE_PATH}}, SampleValue.AUDIO_BYTES
        )
        self.webhook = WebhookHarness(ChannelName.TELEGRAM)
        messenger = TelegramMessenger(self.bot, TelegramMessageBuilder())  # type: ignore[arg-type]
        self.worker = WorkerHarness(items=(SampleData.item(),), results=results, messenger=messenger)
        self._requests = RequestFactory()

    def deliver(self, body: bytes) -> int:
        """Deliver one update and run whatever it queued; return the webhook's status."""
        status = self.webhook.endpoint.dispatch(self._requests.telegram_post(body)).status
        for message in self.webhook.queue.queued:
            self.worker.ledger.claim(message)
            self.worker.endpoint.dispatch(self._requests.task(self.worker.codec.encode(message)))
        self.webhook.queue.queued.clear()
        return status

    def tap(self, number: int = 0) -> int:
        """Tap answer `number` under the bot's latest reply, as Telegram would report it."""
        update = json.loads(FixtureLoader().load(FixtureName.TELEGRAM_YES_TAP))
        query = update[TelegramField.CALLBACK_QUERY]
        rows = self.replies()[-1][TelegramField.REPLY_MARKUP][TelegramField.INLINE_KEYBOARD]
        query[TelegramField.DATA] = [key for row in rows for key in row][number][TelegramField.CALLBACK_DATA]
        query[TelegramField.ID] = str(len(self.bot.calls))
        return self.deliver(json.dumps(update).encode())

    def replies(self) -> list[dict[str, object]]:
        """Every message the bot sent."""
        return self.bot.sent(TelegramMethod.SEND_MESSAGE)


class TelegramFlowTest(unittest.TestCase):
    """Message, Yes, Undo; a question and its answer; who is answered and who is not."""

    def setUp(self) -> None:
        self.fixtures = FixtureLoader()

    def test_message_yes_undo(self) -> None:
        chat = TelegramConversation()
        with self.assertLogs():
            self.assertEqual(HttpStatus.OK, chat.deliver(self.fixtures.load(FixtureName.TELEGRAM_TEXT)))
            self.assertEqual({}, chat.worker.calendar.events)
            chat.tap()
            self.assertEqual(1, len(chat.worker.calendar.events))
            chat.tap()
        self.assertEqual({}, chat.worker.calendar.events)
        self.assertEqual(ReplyText.UNDONE.format(1), chat.replies()[-1][TelegramField.TEXT])
        # The 👍 goes on your message, not on the button's.
        reacted = [body[TelegramField.MESSAGE_ID] for body in chat.bot.sent(TelegramMethod.SET_REACTION)]
        self.assertEqual([TelegramSample.MESSAGE_NUMBER], reacted)

    def test_a_question_answered_by_a_tap_leads_to_a_proposal_that_can_be_accepted(self) -> None:
        question = SampleData.asking(SampleText.QUESTION, SampleText.OPTION, SampleText.OTHER_OPTION)
        chat = TelegramConversation(question, SampleData.result(SampleData.create()))
        with self.assertLogs():
            chat.deliver(self.fixtures.load(FixtureName.TELEGRAM_TEXT))
            chat.tap(1)
            self.assertEqual(SampleText.OTHER_OPTION, chat.worker.extractor.requests[-1].text)
            chat.tap()
        self.assertEqual(1, len(chat.worker.calendar.events))

    def test_a_voice_note_is_downloaded_and_understood(self) -> None:
        chat = TelegramConversation()
        with self.assertLogs():
            chat.deliver(self.fixtures.load(FixtureName.TELEGRAM_VOICE))
        audio = chat.worker.extractor.requests[0].audio
        self.assertEqual(SampleValue.AUDIO_BYTES, audio.data if audio else None)

    def test_start_gets_the_welcome(self) -> None:
        chat = TelegramConversation()
        with self.assertLogs():
            chat.deliver(self.fixtures.load(FixtureName.TELEGRAM_START))
        self.assertEqual([ReplyText.WELCOME], [reply[TelegramField.TEXT] for reply in chat.replies()])

    def test_strangers_and_groups_get_no_answer(self) -> None:
        chat = TelegramConversation()
        with self.assertLogs():
            for name in (FixtureName.TELEGRAM_STRANGER, FixtureName.TELEGRAM_GROUP):
                self.assertEqual(HttpStatus.OK, chat.deliver(self.fixtures.load(name)))
        self.assertEqual([], chat.bot.calls)

    def test_a_repeated_delivery_is_handled_once(self) -> None:
        chat = TelegramConversation()
        with self.assertLogs():
            chat.deliver(self.fixtures.load(FixtureName.TELEGRAM_TEXT))
            chat.deliver(self.fixtures.load(FixtureName.TELEGRAM_TEXT))
        self.assertEqual(1, len(chat.replies()))


class TelegramWebhookTest(unittest.TestCase):
    """Only Telegram, which was given the secret, can post to the webhook."""

    def setUp(self) -> None:
        self.endpoint = WebhookHarness(ChannelName.TELEGRAM).endpoint
        self.requests = RequestFactory()
        self.body = FixtureLoader().load(FixtureName.TELEGRAM_TEXT)

    def test_a_missing_or_wrong_secret_is_refused(self) -> None:
        for request in (
            self.requests.post(self.body),
            self.requests.signed_post(self.body),
            self.requests.telegram_post(self.body, TelegramSample.WRONG_SECRET),
        ):
            with self.subTest(headers=request.headers), self.assertLogs():
                self.assertEqual(HttpStatus.FORBIDDEN, self.endpoint.dispatch(request).status)

    def test_there_is_no_subscription_check(self) -> None:
        with self.assertLogs():
            reply = self.endpoint.dispatch(self.requests.get({WebhookSample.OTHER_MODE: SampleValue.VERIFY_TOKEN}))
        self.assertEqual(HttpStatus.METHOD_NOT_ALLOWED, reply.status)
