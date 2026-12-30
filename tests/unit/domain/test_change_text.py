"""How remembered events and waiting requests read in the prompt's "What you remember" part."""

from __future__ import annotations

import unittest
from datetime import timedelta

from agent.constants.calendar import EventColourId
from agent.constants.categories import ChangeKind, ColourWord
from agent.constants.gemini import MemoryPromptText
from agent.domain.change_text import ChangeText
from agent.domain.models import ConversationState, EventPatch, ProposedChange, Scratchpad
from agent.prompts.memory_writer import MemoryPromptWriter
from tests.constants.replies import ReplySample
from tests.constants.values import SampleText, SampleValue
from tests.support.samples import SampleData


class ChangeTextTest(unittest.TestCase):
    """ChangeText names colours and lists what a change does."""

    def test_colour_names(self) -> None:
        text = ChangeText()
        self.assertEqual(ColourWord.RED.value, text.colour(EventColourId.TOMATO))
        self.assertEqual(MemoryPromptText.DEFAULT_COLOUR, text.colour(SampleText.UNKNOWN_CATEGORY))

    def test_empty_patch_reads_as_nothing(self) -> None:
        self.assertFalse(ChangeText().patch(EventPatch()))


class MemoryPromptWriterTest(unittest.TestCase):
    """MemoryPromptWriter lists E1 first, then what waits for an answer."""

    def setUp(self) -> None:
        self.writer = MemoryPromptWriter()
        self.expires = SampleData.now() + timedelta(hours=1)

    def test_nothing_remembered_and_nothing_waiting(self) -> None:
        lines = self.writer.write(ConversationState()).splitlines()
        self.assertEqual(
            [MemoryPromptText.EVENTS_HEADER, MemoryPromptText.NO_EVENTS, SampleValue.BLANK.strip(), MemoryPromptText.NOTHING_WAITING],
            lines,
        )

    def test_events_newest_first_with_colour(self) -> None:
        older = SampleData.entry(event_id=SampleValue.OTHER_EVENT_ID, touched_at=SampleData.now() - timedelta(hours=1))
        newer = SampleData.entry(title=SampleText.NEW_TITLE, colour_id=EventColourId.TOMATO)
        lines = self.writer.write(ConversationState(memory=(older, newer))).splitlines()
        first = MemoryPromptText.EVENT_LINE.format(
            label=SampleValue.LABEL, title=SampleText.NEW_TITLE, when=ReplySample.TIMED, colour=ColourWord.RED.value
        )
        second = MemoryPromptText.EVENT_LINE.format(
            label=SampleValue.OTHER_LABEL, title=SampleText.TITLE, when=ReplySample.TIMED, colour=ColourWord.BLUE.value
        )
        self.assertEqual([first, second], lines[1:3])

    def test_waiting_proposal(self) -> None:
        change = ProposedChange(ChangeKind.DELETE, target=SampleData.entry())
        state = ConversationState(scratchpad=Scratchpad(SampleValue.MESSAGE_ID, self.expires, changes=(change,)))
        lines = self.writer.write(state).splitlines()
        self.assertEqual(MemoryPromptText.PROPOSAL_HEADER, lines[-2])
        self.assertEqual(MemoryPromptText.WAITING_LINE.format(ChangeText().proposed(change)), lines[-1])

    def test_waiting_question_with_numbered_options(self) -> None:
        question = Scratchpad(
            SampleValue.MESSAGE_ID, self.expires, question=SampleText.QUESTION, options=(SampleText.OPTION, SampleText.OTHER_OPTION)
        )
        lines = self.writer.write(ConversationState(scratchpad=question)).splitlines()
        self.assertEqual(
            [
                MemoryPromptText.QUESTION_HEADER,
                MemoryPromptText.WAITING_LINE.format(SampleText.QUESTION),
                MemoryPromptText.OPTION_LINE.format(1, SampleText.OPTION),
                MemoryPromptText.OPTION_LINE.format(2, SampleText.OTHER_OPTION),
            ],
            lines[-4:],
        )
