"""The Telegram setup tool: the token, the one-time link that finds you, and the webhook."""

from __future__ import annotations

import contextlib
import io
import re
import tempfile
import unittest
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from unittest import mock

from agent.constants.app import Separator
from agent.constants.telegram import TelegramField, TelegramMethod, TelegramValue
from agent.constants.telegram_setup import TelegramSetupCli, TelegramSetupText, TelegramSetupValue
from agent.core.config import TelegramApiSettings
from agent.core.errors import ConfigurationError, PermanentIntegrationError
from tests.constants.telegram import TelegramSample
from tests.support.doubles import FakeBot
from tools.telegram_setup import OwnerFinder, SecretFiles, TelegramSetup, TelegramSetupCommand, TelegramSetupError


class LinkOpener(FakeBot):
    """A bot whose link gets opened: first a stranger writes something else, then you press Start."""

    def __init__(self, output: io.StringIO) -> None:
        super().__init__({TelegramMethod.GET_ME: {TelegramField.USERNAME: TelegramSample.BOT_NAME}})
        self._output = output
        self._next_id = 1

    def call(self, method: str, parameters: Mapping[str, Any]) -> Any:
        result = super().call(method, parameters)
        if method != TelegramMethod.GET_UPDATES:
            return result
        if self._next_id == 1:
            return [self._update(TelegramSample.STRANGER_ID, TelegramSample.OTHER_CODE), self._photo()]
        shown = re.search(TelegramSample.LINK_CODE, self._output.getvalue())
        return [self._update(TelegramSample.USER_ID, shown.group(1) if shown else Separator.EMPTY)]

    def _update(self, user_id: int, text: str) -> dict[str, Any]:
        user = {TelegramField.ID: user_id, TelegramField.FIRST_NAME: TelegramSample.FIRST_NAME}
        return self._numbered({TelegramField.MESSAGE: {TelegramField.FROM: user, TelegramField.TEXT: text}})

    def _photo(self) -> dict[str, Any]:
        return self._numbered({TelegramField.MESSAGE: {TelegramField.FROM: {TelegramField.ID: TelegramSample.STRANGER_ID}}})

    def _numbered(self, update: dict[str, Any]) -> dict[str, Any]:
        self._next_id += 1
        return {TelegramField.UPDATE_ID: self._next_id, **update}


class SetupTestCase(unittest.TestCase):
    """A temporary secrets folder, captured output, and a bot whose link gets opened."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.files = SecretFiles(self.folder)
        self.output = io.StringIO()
        self.bot = LinkOpener(self.output)
        self.asked: list[str] = []

    def ask(self, prompt: str) -> str:
        """The hidden prompt: the token, pasted with a line break after it."""
        self.asked.append(prompt)
        return TelegramSample.BOT_TOKEN + Separator.NEW_LINE

    def connect(self, settings: TelegramApiSettings) -> FakeBot:
        """Hand out the stand-in bot instead of a real connection."""
        self.assertEqual(TelegramSample.BOT_TOKEN, settings.bot_token)
        return self.bot

    def setup_tool(self) -> TelegramSetup:
        """The setup tool, wired to the stand-ins."""
        return TelegramSetup(self.files, self.ask, self.connect)  # type: ignore[arg-type]

    def run_setup(self) -> str:
        """Run the whole setup and return what it printed."""
        with contextlib.redirect_stdout(self.output):
            self.setup_tool().run()
        return self.output.getvalue()


class TelegramSetupTest(SetupTestCase):
    """TelegramSetup saves the token, a webhook secret and your user id, and asks only for what is missing."""

    def test_first_run_saves_everything_and_never_prints_the_token(self) -> None:
        printed = self.run_setup()
        self.assertEqual(TelegramSample.BOT_TOKEN, self.files.read(TelegramSetupValue.TOKEN_FILE))
        self.assertEqual(str(TelegramSample.USER_ID), self.files.read(TelegramSetupValue.USERS_FILE))
        secret = self.files.read(TelegramSetupValue.WEBHOOK_SECRET_FILE)
        self.assertEqual(2 * TelegramSetupValue.WEBHOOK_SECRET_BYTES, len(secret))
        self.assertNotIn(TelegramSample.TOKEN_SECRET_PART, printed)
        self.assertNotIn(secret, printed)

    def test_you_are_told_in_the_chat_that_it_worked(self) -> None:
        self.run_setup()
        sent = self.bot.sent(TelegramMethod.SEND_MESSAGE)
        self.assertEqual([TelegramSample.USER_ID], [body[TelegramField.CHAT_ID] for body in sent])

    def test_a_second_run_keeps_the_files_and_asks_nothing(self) -> None:
        self.run_setup()
        secret = self.files.read(TelegramSetupValue.WEBHOOK_SECRET_FILE)
        self.bot.calls.clear()
        self.run_setup()
        self.assertEqual(1, len(self.asked))
        self.assertEqual([TelegramMethod.GET_ME], [method for method, _ in self.bot.calls])
        self.assertEqual(secret, self.files.read(TelegramSetupValue.WEBHOOK_SECRET_FILE))

    def test_a_token_telegram_refuses_is_not_saved(self) -> None:
        self.bot.errors[TelegramMethod.GET_ME] = PermanentIntegrationError(TelegramSample.REFUSED_TEXT)
        with self.assertRaises(PermanentIntegrationError):
            self.run_setup()
        self.assertFalse((self.folder / TelegramSetupValue.TOKEN_FILE).exists())

    def test_something_that_is_not_a_token_is_refused_before_any_call(self) -> None:
        setup = TelegramSetup(self.files, str.upper, self.connect)  # type: ignore[arg-type]
        with self.assertRaises(ConfigurationError):
            setup.run()
        self.assertEqual([], self.bot.calls)

    def test_the_webhook_gets_the_address_and_the_secret(self) -> None:
        self.files.save(TelegramSetupValue.TOKEN_FILE, TelegramSample.BOT_TOKEN)
        self.files.save(TelegramSetupValue.WEBHOOK_SECRET_FILE, TelegramSample.WEBHOOK_SECRET)
        self.setup_tool().set_webhook(TelegramSample.WEBHOOK_URL)
        expected = {
            TelegramField.URL: TelegramSample.WEBHOOK_URL,
            TelegramField.SECRET_TOKEN: TelegramSample.WEBHOOK_SECRET,
            TelegramField.ALLOWED_UPDATES: TelegramValue.UPDATE_KINDS,
        }
        self.assertEqual([expected], self.bot.sent(TelegramMethod.SET_WEBHOOK))


class OwnerFinderTest(SetupTestCase):
    """Only the person with the code from the link is taken for you."""

    def test_a_stranger_writing_first_is_not_taken_for_you(self) -> None:
        with contextlib.redirect_stdout(self.output):
            owner = OwnerFinder(self.bot).find(TelegramSample.BOT_NAME)  # type: ignore[arg-type]
        self.assertEqual((TelegramSample.USER_ID, TelegramSample.FIRST_NAME), (owner.user_id, owner.name))

    def test_the_update_with_the_code_is_marked_as_read(self) -> None:
        with contextlib.redirect_stdout(self.output):
            OwnerFinder(self.bot).find(TelegramSample.BOT_NAME)  # type: ignore[arg-type]
        polls = self.bot.sent(TelegramMethod.GET_UPDATES)
        self.assertEqual([0, 4, 5], [poll[TelegramField.OFFSET] for poll in polls])
        self.assertEqual(0, polls[-1][TelegramField.TIMEOUT])

    def test_waiting_ends(self) -> None:
        with contextlib.redirect_stdout(self.output), self.assertRaises(TelegramSetupError) as raised:
            OwnerFinder(self.bot, wait_seconds=0).find(TelegramSample.BOT_NAME)  # type: ignore[arg-type]
        self.assertEqual(TelegramSetupText.NO_ANSWER, str(raised.exception))


class TelegramSetupCommandTest(SetupTestCase):
    """The command line sets up by default, sets the webhook when given one, and returns 1 when it cannot."""

    def main(self, *arguments: str) -> int:
        with contextlib.redirect_stdout(self.output), contextlib.redirect_stderr(self.output):
            return TelegramSetupCommand().main([TelegramSetupCli.SECRETS, str(self.folder), *arguments])

    def test_setup_and_webhook_are_run(self) -> None:
        with mock.patch.object(TelegramSetup, TelegramSetup.run.__name__) as run:
            self.assertEqual(0, self.main())
        run.assert_called_once_with()
        with mock.patch.object(TelegramSetup, TelegramSetup.set_webhook.__name__) as set_webhook:
            self.assertEqual(0, self.main(TelegramSetupCli.WEBHOOK, TelegramSample.WEBHOOK_URL))
        set_webhook.assert_called_once_with(TelegramSample.WEBHOOK_URL)

    def test_a_webhook_before_the_setup_says_what_to_run(self) -> None:
        self.assertEqual(1, self.main(TelegramSetupCli.WEBHOOK, TelegramSample.WEBHOOK_URL))
        self.assertIn(TelegramSetupValue.WEBHOOK_SECRET_FILE, self.output.getvalue())
