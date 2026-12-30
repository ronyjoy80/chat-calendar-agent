"""The local chat: the terminal stands in for WhatsApp, memory for Firestore; the pipeline is the deployed one."""

from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest
from functools import cached_property
from pathlib import Path
from unittest import mock

from agent.adapters.local.console_messenger import ConsoleMessenger
from agent.adapters.local.memory_stores import InMemoryConversationStore, InMemoryLedger
from agent.constants.app import Encoding, EnvVar
from agent.constants.categories import LedgerStatus
from agent.constants.gemini import MemoryPromptText
from agent.constants.limits import Limit
from agent.constants.local_chat import LocalChatCli, LocalChatCommandWord, LocalChatText, LocalChatValue
from agent.constants.replies import ButtonLabel, Emoji, ReplyText
from agent.constants.whatsapp import ButtonId
from agent.core.config import SettingsLoader
from agent.core.errors import (
    AudioTooLongError,
    ConfigurationError,
    PermanentIntegrationError,
    TransientIntegrationError,
)
from agent.domain.clock import Clock
from agent.domain.models import ReplyButton, Scratchpad
from agent.ports.calendar import CalendarGateway
from agent.ports.extractor import ActionItemExtractor
from tests.constants.tools import LocalChatSample
from tests.constants.values import SampleText, SampleValue
from tests.support.fakes import FakeCalendar, FakeExtractor, FixedClock
from tests.support.samples import SampleData
from tools.local_chat import LocalChat, LocalChatCommand, LocalSecrets, LocalServiceContainer


class ScriptedReader:
    """Hands the chat one typed line per prompt, then ends the input."""

    def __init__(self, *lines: str) -> None:
        self.lines = list(lines)

    def read(self, prompt: str) -> str:
        if not self.lines:
            raise EOFError
        return self.lines.pop(0)


class FakeLocalContainer(LocalServiceContainer):
    """The local chat's container with the fake model, calendar and clock, so nothing reaches Google."""

    def __init__(self, console: ConsoleMessenger, extractor: FakeExtractor, calendar: FakeCalendar) -> None:
        environ = {
            EnvVar.GEMINI_API_KEY: SampleValue.GEMINI_KEY,
            EnvVar.GOOGLE_CALENDAR_CREDENTIALS: SampleValue.CREDENTIALS_JSON,
            EnvVar.LOG_LEVEL: LocalChatSample.LOG_LEVEL,
        }
        super().__init__(SettingsLoader(environ), console)
        self._fake_extractor = extractor
        self._fake_calendar = calendar

    @cached_property
    def extractor(self) -> ActionItemExtractor:
        return self._fake_extractor

    @cached_property
    def calendar(self) -> CalendarGateway:
        return self._fake_calendar

    @cached_property
    def clock(self) -> Clock:
        return FixedClock()


class TemporaryFolder:
    """A temporary folder for one test, removed afterwards."""

    def __init__(self, test: unittest.TestCase) -> None:
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.path = Path(folder.name)

    def write(self, name: str, data: bytes) -> Path:
        path = self.path / name
        path.write_bytes(data)
        return path


class ConsoleMessengerTest(unittest.TestCase):
    """ConsoleMessenger prints replies, numbers the answers, and reads voice notes from files."""

    def setUp(self) -> None:
        self.output = io.StringIO()
        self.console = ConsoleMessenger(self.output)
        self.yes = ButtonId.YES.format(SampleValue.MESSAGE_ID)
        self.buttons = [ReplyButton(self.yes, ButtonLabel.YES), ReplyButton(SampleValue.MESSAGE_ID, ButtonLabel.NO)]

    def test_answers_are_numbered_and_tapped_by_number(self) -> None:
        self.console.send_buttons(SampleValue.SENDER, SampleText.QUESTION, self.buttons)
        lines = self.output.getvalue().splitlines()
        self.assertEqual(LocalChatText.REPLY.format(SampleText.QUESTION), lines[0])
        self.assertEqual(LocalChatText.BUTTON.format(1, ButtonLabel.YES), lines[1])
        self.assertEqual(self.yes, self.console.tap(LocalChatSample.FIRST))
        for choice in (LocalChatSample.NOT_LISTED, SampleText.TITLE):
            with self.subTest(choice=choice):
                self.assertIsNone(self.console.tap(choice))

    def test_a_plain_reply_clears_the_answers(self) -> None:
        self.console.send_buttons(SampleValue.SENDER, SampleText.QUESTION, self.buttons)
        self.console.send_text(SampleValue.SENDER, ReplyText.DECLINED)
        self.assertIsNone(self.console.tap(LocalChatSample.FIRST))

    def test_reaction_is_printed(self) -> None:
        self.console.react(SampleValue.SENDER, SampleValue.MESSAGE_ID, Emoji.DONE)
        self.console.mark_read(SampleValue.MESSAGE_ID)
        self.assertEqual(LocalChatText.REACTION.format(Emoji.DONE), self.output.getvalue().strip())

    def test_voice_note_file_is_read_like_a_download(self) -> None:
        path = TemporaryFolder(self).write(LocalChatSample.VOICE_FILE, SampleValue.AUDIO_BYTES)
        clip = self.console.download_media(self.console.add_media(path, SampleValue.MIME_OGG))
        self.assertEqual((SampleValue.AUDIO_BYTES, SampleValue.MIME_OGG), (clip.data, clip.mime_type))

    def test_too_big_or_unknown_voice_note(self) -> None:
        path = TemporaryFolder(self).write(LocalChatSample.VOICE_FILE, bytes(Limit.MAX_AUDIO_BYTES + 1))
        with self.assertRaises(AudioTooLongError):
            self.console.download_media(self.console.add_media(path, SampleValue.MIME_OGG))
        with self.assertRaises(PermanentIntegrationError):
            self.console.download_media(SampleValue.MEDIA_ID)


class InMemoryStoresTest(unittest.TestCase):
    """The in-memory ledger and conversation store behave like their Firestore versions."""

    def test_ledger(self) -> None:
        ledger = InMemoryLedger()
        self.assertTrue(ledger.claim(SampleData.message()))
        self.assertFalse(ledger.claim(SampleData.message()))
        ledger.record_events(SampleValue.MESSAGE_ID, [SampleValue.EVENT_ID])
        ledger.mark(SampleValue.MESSAGE_ID, LedgerStatus.DONE)
        record = ledger.record(SampleValue.MESSAGE_ID)
        assert record is not None
        self.assertEqual((SampleValue.SENDER, LedgerStatus.DONE, (SampleValue.EVENT_ID,)), (record.sender, record.status, record.event_ids))
        ledger.release(SampleValue.MESSAGE_ID)
        self.assertIsNone(ledger.record(SampleValue.MESSAGE_ID))

    def test_conversation_store(self) -> None:
        store = InMemoryConversationStore()
        waiting = Scratchpad(SampleValue.MESSAGE_ID, SampleData.now(), question=SampleText.QUESTION)
        store.hold(SampleValue.SENDER, waiting)
        store.save_memory(SampleValue.SENDER, [SampleData.entry()])
        store.drop(SampleValue.SENDER, SampleValue.OTHER_MESSAGE_ID)
        self.assertEqual(waiting, store.load(SampleValue.SENDER).scratchpad)
        store.drop(SampleValue.SENDER, SampleValue.MESSAGE_ID)
        self.assertIsNone(store.load(SampleValue.SENDER).scratchpad)
        self.assertEqual((SampleData.entry(),), store.load(SampleValue.SENDER).memory)


class LocalSecretsTest(unittest.TestCase):
    """LocalSecrets fills in the Gemini key and the Calendar credentials from the secrets folder."""

    def setUp(self) -> None:
        self.folder = TemporaryFolder(self)

    def write_both(self) -> None:
        self.folder.write(LocalChatValue.GEMINI_KEY_FILE, SampleValue.GEMINI_KEY.encode(Encoding.UTF8))
        self.folder.write(LocalChatValue.CALENDAR_FILE, SampleValue.CREDENTIALS_JSON.encode(Encoding.UTF8))

    def test_files_fill_the_settings_and_logging_is_quiet(self) -> None:
        self.write_both()
        environ = LocalSecrets(self.folder.path).environ({})
        self.assertEqual(SampleValue.GEMINI_KEY, environ[EnvVar.GEMINI_API_KEY])
        self.assertEqual(SampleValue.CREDENTIALS_JSON, environ[EnvVar.GOOGLE_CALENDAR_CREDENTIALS])
        self.assertEqual(LocalChatValue.LOG_LEVEL, environ[EnvVar.LOG_LEVEL])

    def test_a_value_already_set_wins(self) -> None:
        self.write_both()
        base = {EnvVar.GEMINI_API_KEY: SampleValue.ACCESS_TOKEN, EnvVar.LOG_LEVEL: LocalChatSample.LOG_LEVEL}
        environ = LocalSecrets(self.folder.path).environ(base)
        self.assertEqual(SampleValue.ACCESS_TOKEN, environ[EnvVar.GEMINI_API_KEY])
        self.assertEqual(LocalChatSample.LOG_LEVEL, environ[EnvVar.LOG_LEVEL])

    def test_missing_file_names_the_file_only(self) -> None:
        self.folder.write(LocalChatValue.GEMINI_KEY_FILE, SampleValue.GEMINI_KEY.encode(Encoding.UTF8))
        with self.assertRaises(ConfigurationError) as raised:
            LocalSecrets(self.folder.path).environ({})
        self.assertIn(LocalChatValue.CALENDAR_FILE, str(raised.exception))
        self.assertNotIn(SampleValue.GEMINI_KEY, str(raised.exception))


class LocalChatTest(unittest.TestCase):
    """LocalChat sends each typed line through the deployed pipeline and prints what WhatsApp would show."""

    def setUp(self) -> None:
        self.output = io.StringIO()
        self.calendar = FakeCalendar()
        self.extractor = FakeExtractor(SampleData.result(SampleData.create()))
        self.container = FakeLocalContainer(ConsoleMessenger(self.output), self.extractor, self.calendar)

    def chat(self, *lines: str) -> ScriptedReader:
        reader = ScriptedReader(*lines)
        LocalChat(self.container, reader.read, self.output).run()
        return reader

    def test_message_then_yes_adds_the_event_and_memory_shows_it(self) -> None:
        reader = self.chat(
            SampleText.MESSAGE,
            LocalChatSample.FIRST,
            SampleValue.BLANK,
            LocalChatCommandWord.MEMORY,
            LocalChatCommandWord.QUIT,
            SampleText.MESSAGE,
        )
        self.assertEqual([SampleText.TITLE], [draft.summary for draft in self.calendar.events.values()])
        text = self.output.getvalue()
        self.assertIn(ReplyText.PROPOSAL_HEADER, text)
        self.assertIn(ReplyText.DONE_HEADER, text)
        self.assertIn(LocalChatText.BUTTON.format(1, ButtonLabel.UNDO), text)
        self.assertIn(MemoryPromptText.LABEL.format(1), text)
        self.assertEqual([SampleText.MESSAGE], reader.lines)

    def test_number_with_no_listed_answers_is_text(self) -> None:
        self.chat(LocalChatSample.NOT_LISTED)
        self.assertEqual(LocalChatSample.NOT_LISTED, self.extractor.requests[0].text)

    def test_unknown_command_and_bad_voice_lines(self) -> None:
        self.chat(
            LocalChatSample.UNKNOWN_COMMAND,
            LocalChatSample.VOICE_LINE.format(SampleValue.BLANK).rstrip(),
            LocalChatSample.VOICE_LINE.format(LocalChatSample.TEXT_FILE),
            LocalChatSample.VOICE_LINE.format(LocalChatSample.MISSING_VOICE),
        )
        text = self.output.getvalue()
        for expected in (
            LocalChatText.UNKNOWN_COMMAND,
            LocalChatText.NO_VOICE_FILE,
            LocalChatText.UNKNOWN_AUDIO,
            LocalChatText.NO_FILE.format(Path(LocalChatSample.MISSING_VOICE)),
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, text)
        self.assertEqual([], self.extractor.requests)

    def test_voice_note_goes_to_the_model_as_audio(self) -> None:
        path = TemporaryFolder(self).write(LocalChatSample.VOICE_FILE, SampleValue.AUDIO_BYTES)
        self.chat(LocalChatSample.VOICE_LINE.format(path))
        audio = self.extractor.requests[0].audio
        assert audio is not None
        self.assertEqual((SampleValue.AUDIO_BYTES, SampleValue.MIME_OGG), (audio.data, audio.mime_type))

    def test_failure_gets_the_whatsapp_apology(self) -> None:
        self.extractor.error = TransientIntegrationError(SampleValue.PROJECT)
        with self.assertLogs():
            self.chat(SampleText.MESSAGE)
        self.assertIn(LocalChatText.REPLY.format(ReplyText.FAILED), self.output.getvalue())
        self.assertEqual({}, self.calendar.events)


class LocalChatCommandTest(unittest.TestCase):
    """The command stops with a clear message when the secrets are missing, before any chat."""

    def test_missing_secrets_stop_before_chatting(self) -> None:
        folder = TemporaryFolder(self)
        errors = io.StringIO()
        with mock.patch.dict(os.environ), contextlib.redirect_stderr(errors):
            os.environ.pop(EnvVar.GEMINI_API_KEY, None)
            os.environ.pop(EnvVar.GOOGLE_CALENDAR_CREDENTIALS, None)
            code = LocalChatCommand().main([LocalChatCli.SECRETS, str(folder.path)])
        self.assertEqual(1, code)
        self.assertIn(LocalChatValue.GEMINI_KEY_FILE, errors.getvalue())
