"""The model's whole answer becomes checked ChangeRequests, or a question when it was unsure."""

from __future__ import annotations

import unittest

from agent.constants.calendar import EventColourId
from agent.constants.categories import ColourWord, Intent
from agent.constants.gemini import ExtractionField
from agent.constants.limits import Limit
from agent.domain.change_requests import ChangeRequestFactory, ExtractionAnswerReader
from tests.constants.values import SampleText, SampleTime, SampleValue
from tests.support.samples import SampleData


class ChangeRequestFactoryTest(unittest.TestCase):
    """ChangeRequestFactory keeps what each item asks for and drops the rest."""

    def setUp(self) -> None:
        self.factory = ChangeRequestFactory()
        self.zone = SampleData.zone()

    def update(self, **changes: object) -> dict[str, object]:
        raw = SampleData.raw_item(
            intent=Intent.UPDATE.value, target=SampleValue.LABEL, title=None, start=None, end=None, location=None
        )
        raw.update(changes)
        return raw

    def test_create_carries_the_checked_item(self) -> None:
        request = self.factory.build(SampleData.raw_item(), self.zone)
        assert request is not None and request.item is not None
        self.assertEqual(Intent.CREATE, request.intent)
        self.assertEqual(SampleText.TITLE, request.item.title)

    def test_colour_change_names_its_target_and_colour(self) -> None:
        request = self.factory.build(self.update(colour=ColourWord.RED.value, target=SampleValue.LABEL.lower()), self.zone)
        assert request is not None
        self.assertEqual(Intent.UPDATE, request.intent)
        self.assertEqual(SampleValue.LABEL, request.target)
        self.assertEqual(EventColourId.TOMATO, request.colour_id)
        self.assertIsNone(request.start)

    def test_move_keeps_the_new_time_in_the_local_zone(self) -> None:
        request = self.factory.build(self.update(start=SampleTime.MOVED_START_ISO), self.zone)
        assert request is not None
        self.assertEqual(SampleData.local(SampleTime.MOVED_START_LOCAL), request.start)
        self.assertIsNone(request.day)

    def test_rename_and_new_day(self) -> None:
        request = self.factory.build(self.update(title=SampleText.NEW_TITLE, date=SampleTime.DAY_ISO), self.zone)
        assert request is not None
        self.assertEqual(SampleText.NEW_TITLE, request.title)
        self.assertEqual(SampleData.day(SampleTime.DAY), request.day)

    def test_change_with_nothing_to_change_is_dropped(self) -> None:
        for raw in (self.update(), self.update(colour=SampleText.UNKNOWN_CATEGORY)):
            with self.subTest(raw=raw):
                self.assertIsNone(self.factory.build(raw, self.zone))

    def test_delete_confirm_and_decline(self) -> None:
        delete = self.factory.build(self.update(intent=Intent.DELETE.value), self.zone)
        assert delete is not None
        self.assertEqual((Intent.DELETE, SampleValue.LABEL), (delete.intent, delete.target))
        for intent in (Intent.CONFIRM, Intent.DECLINE):
            with self.subTest(intent=intent):
                request = self.factory.build(SampleData.raw_item(intent=intent.value), self.zone)
                assert request is not None
                self.assertEqual(intent, request.intent)
                self.assertIsNone(request.item)

    def test_nothing_and_unknown_intents_are_dropped(self) -> None:
        for intent in (Intent.NONE.value, SampleText.UNKNOWN_CATEGORY, None):
            with self.subTest(intent=intent):
                self.assertIsNone(self.factory.build(SampleData.raw_item(intent=intent), self.zone))
        self.assertIsNone(self.factory.build(SampleData.raw_item(title=None), self.zone))

    def test_build_all_keeps_valid_items_up_to_the_cap(self) -> None:
        raw_items = [SampleData.raw_item() for _ in range(Limit.MAX_ITEMS_PER_MESSAGE + 3)]
        raw_items.append(SampleData.raw_item(intent=Intent.NONE.value))
        raw_items.append(SampleText.TITLE)
        self.assertEqual(Limit.MAX_ITEMS_PER_MESSAGE, len(self.factory.build_all(raw_items, self.zone)))

    def test_build_all_ignores_anything_but_a_list(self) -> None:
        self.assertEqual((), self.factory.build_all(SampleData.raw_item(), self.zone))
        self.assertEqual((), self.factory.build_all(None, self.zone))


class ExtractionAnswerReaderTest(unittest.TestCase):
    """A question wins over items: the model was not sure what was meant."""

    def setUp(self) -> None:
        self.reader = ExtractionAnswerReader()
        self.zone = SampleData.zone()

    def test_items_and_transcript(self) -> None:
        answer = {ExtractionField.TRANSCRIPT: SampleText.PADDED_TITLE, ExtractionField.ITEMS: [SampleData.raw_item()]}
        result = self.reader.read(answer, self.zone)
        self.assertEqual(1, len(result.requests))
        self.assertEqual(SampleText.TITLE, result.transcript)
        self.assertIsNone(result.question)

    def test_question_drops_the_items_and_blank_options(self) -> None:
        answer = {
            ExtractionField.ITEMS: [SampleData.raw_item()],
            ExtractionField.QUESTION: SampleText.QUESTION,
            ExtractionField.OPTIONS: [SampleText.OPTION, SampleValue.BLANK, SampleText.OTHER_OPTION, 7],
        }
        result = self.reader.read(answer, self.zone)
        self.assertEqual((), result.requests)
        self.assertEqual(SampleText.QUESTION, result.question)
        self.assertEqual((SampleText.OPTION, SampleText.OTHER_OPTION), result.options)

    def test_options_are_capped(self) -> None:
        answer = {
            ExtractionField.QUESTION: SampleText.QUESTION,
            ExtractionField.OPTIONS: [SampleText.LONG_OPTION * 2] * (Limit.MAX_OPTIONS + 4),
        }
        result = self.reader.read(answer, self.zone)
        self.assertEqual(Limit.MAX_OPTIONS, len(result.options))
        self.assertTrue(all(len(option) <= Limit.MAX_OPTION_CHARS for option in result.options))

    def test_blank_question_is_no_question(self) -> None:
        result = self.reader.read({ExtractionField.QUESTION: SampleValue.BLANK, ExtractionField.ITEMS: []}, self.zone)
        self.assertIsNone(result.question)
