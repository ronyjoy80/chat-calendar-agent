"""One handler per message kind: text, voice note, button tap, and everything else."""

from __future__ import annotations

import unittest

from agent.application.handlers.base import MessageHandlerRegistry
from agent.constants.calendar import EventText
from agent.constants.categories import MessageKind
from agent.constants.limits import Limit
from agent.constants.replies import ReplyText
from agent.core.errors import AudioTooLongError, PermanentIntegrationError
from tests.constants.values import SampleText, SampleValue
from tests.support.harness import WorkerHarness
from tests.support.samples import SampleData


class HandlerRegistryTest(unittest.TestCase):
    """Every message kind has a handler."""

    def test_every_kind_is_handled(self) -> None:
        self.assertEqual(set(MessageKind), set(MessageHandlerRegistry.keys()))


class TextMessageHandlerTest(unittest.TestCase):
    """Text goes to the extractor with the current time, zone and what the agent remembers."""

    def test_text_is_sent_with_now_zone_and_memory(self) -> None:
        harness = WorkerHarness()
        harness.conversation.save_memory(SampleValue.SENDER, [SampleData.entry()])
        harness.handlers.create(MessageKind.TEXT).handle(SampleData.message())
        request = harness.extractor.requests[0]
        self.assertEqual(SampleText.MESSAGE, request.text)
        self.assertIsNone(request.audio)
        self.assertEqual(SampleData.now(), request.now)
        self.assertEqual(harness.zone, request.zone)
        self.assertEqual((SampleData.entry(),), request.memory.memory)

    def test_very_long_text_is_cut(self) -> None:
        harness = WorkerHarness()
        long_text = SampleText.LONG_CHARACTER * (Limit.MAX_TEXT_CHARS + 10)
        harness.handlers.create(MessageKind.TEXT).handle(SampleData.message(text=long_text))
        self.assertEqual(Limit.MAX_TEXT_CHARS, len(harness.extractor.requests[0].text or SampleText.MESSAGE))

    def test_missing_text_is_a_permanent_failure(self) -> None:
        with self.assertRaises(PermanentIntegrationError):
            WorkerHarness().handlers.create(MessageKind.TEXT).handle(SampleData.message(text=None))


class VoiceNoteHandlerTest(unittest.TestCase):
    """Voice notes are downloaded on each attempt and sent to the extractor as audio."""

    def test_voice_note_is_downloaded_and_proposed_with_its_transcript(self) -> None:
        harness = WorkerHarness(items=(SampleData.item(),), transcript=SampleText.TRANSCRIPT)
        outcome = harness.handlers.create(MessageKind.AUDIO).handle(SampleData.voice_message())
        self.assertEqual([SampleValue.MEDIA_ID], harness.messenger.downloads)
        request = harness.extractor.requests[0]
        self.assertEqual(harness.messenger.clip, request.audio)
        self.assertIsNone(request.text)
        self.assertEqual((), outcome.events)
        waiting = harness.conversation.waiting(SampleValue.SENDER)
        assert waiting is not None and waiting.changes[0].draft is not None
        description = waiting.changes[0].draft.description
        self.assertIn(EventText.VOICE_NOTE_LINE.format(SampleText.TRANSCRIPT), description)

    def test_too_long_voice_note_gets_a_polite_reply(self) -> None:
        harness = WorkerHarness()
        harness.messenger.download_error = AudioTooLongError(SampleValue.MEDIA_ID)
        with self.assertLogs():
            harness.handlers.create(MessageKind.AUDIO).handle(SampleData.voice_message())
        self.assertEqual([ReplyText.AUDIO_TOO_LONG], [reply.body for reply in harness.messenger.replies])
        self.assertEqual([], harness.extractor.requests)

    def test_missing_media_id_is_a_permanent_failure(self) -> None:
        with self.assertRaises(PermanentIntegrationError):
            WorkerHarness().handlers.create(MessageKind.AUDIO).handle(SampleData.voice_message(media_id=None))


class UnsupportedHandlerTest(unittest.TestCase):
    """Anything else gets a short note on what the agent reads."""

    def test_unsupported_message_gets_a_note(self) -> None:
        harness = WorkerHarness()
        harness.handlers.create(MessageKind.UNSUPPORTED).handle(SampleData.message(kind=MessageKind.UNSUPPORTED))
        self.assertEqual([ReplyText.UNSUPPORTED], [reply.body for reply in harness.messenger.replies])


class WelcomeHandlerTest(unittest.TestCase):
    """Start and /help get a short introduction."""

    def test_the_welcome_says_how_to_ask(self) -> None:
        harness = WorkerHarness()
        harness.handlers.create(MessageKind.WELCOME).handle(SampleData.message(kind=MessageKind.WELCOME))
        self.assertEqual([ReplyText.WELCOME], [reply.body for reply in harness.messenger.replies])
