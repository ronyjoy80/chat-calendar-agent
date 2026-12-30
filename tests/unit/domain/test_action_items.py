"""The model's raw items become checked ActionItems; anything malformed is dropped."""

from __future__ import annotations

import unittest
from datetime import timezone

from agent.constants.categories import Intent, TaskCategory
from agent.constants.limits import Limit
from agent.domain.action_items import ActionItemFactory
from tests.constants.values import SampleText, SampleTime, SampleValue
from tests.support.samples import SampleData


class ActionItemFactoryTest(unittest.TestCase):
    """ActionItemFactory reads the model's JSON items safely."""

    def setUp(self) -> None:
        self.factory = ActionItemFactory()
        self.zone = SampleData.zone()

    def test_timed_item_is_read_in_the_local_zone(self) -> None:
        item = self.factory.build(SampleData.raw_item(), self.zone)
        assert item is not None
        self.assertEqual(SampleText.TITLE, item.title)
        self.assertEqual(TaskCategory.HEALTH, item.category)
        self.assertEqual(SampleData.local(SampleTime.START_LOCAL), item.start)
        self.assertEqual(SampleData.local(SampleTime.END_LOCAL), item.end)
        self.assertIs(self.zone, item.start.tzinfo)
        self.assertIsNone(item.day)
        self.assertEqual(SampleText.LOCATION, item.location)
        self.assertEqual(0.9, item.confidence)

    def test_a_time_with_a_zone_is_converted_to_the_local_zone(self) -> None:
        item = self.factory.build(SampleData.raw_item(start=SampleTime.START_UTC_ISO, end=None), self.zone)
        assert item is not None and item.start is not None
        self.assertEqual(SampleData.local(SampleTime.START_LOCAL), item.start)
        self.assertNotEqual(timezone.utc, item.start.tzinfo)

    def test_date_only_item_is_all_day(self) -> None:
        raw = SampleData.raw_item(start=None, end=None, date=SampleTime.DAY_ISO)
        item = self.factory.build(raw, self.zone)
        assert item is not None
        self.assertIsNone(item.start)
        self.assertEqual(SampleData.day(SampleTime.DAY), item.day)

    def test_a_start_time_wins_over_a_date(self) -> None:
        item = self.factory.build(SampleData.raw_item(date=SampleTime.DAY_ISO), self.zone)
        assert item is not None
        self.assertIsNone(item.day)

    def test_unreadable_times_are_left_out(self) -> None:
        raw = SampleData.raw_item(start=SampleTime.NOT_A_TIME, end=None, date=SampleTime.NOT_A_TIME)
        item = self.factory.build(raw, self.zone)
        assert item is not None
        self.assertIsNone(item.start)
        self.assertIsNone(item.day)

    def test_items_that_are_not_to_schedule_are_dropped(self) -> None:
        for raw in (
            SampleData.raw_item(intent=Intent.NONE.value),
            SampleData.raw_item(title=None),
            SampleData.raw_item(title=SampleValue.BLANK),
        ):
            with self.subTest(raw=raw):
                self.assertIsNone(self.factory.build(raw, self.zone))

    def test_unknown_category_becomes_personal(self) -> None:
        item = self.factory.build(SampleData.raw_item(category=SampleText.UNKNOWN_CATEGORY), self.zone)
        assert item is not None
        self.assertEqual(TaskCategory.PERSONAL, item.category)

    def test_only_a_real_true_marks_an_item_urgent(self) -> None:
        for value, expected in ((True, True), (SampleText.TITLE, False), (1, False), (None, False)):
            with self.subTest(value=value):
                item = self.factory.build(SampleData.raw_item(urgent=value), self.zone)
                assert item is not None
                self.assertIs(expected, item.urgent)

    def test_confidence_is_kept_between_zero_and_one(self) -> None:
        for value, expected in ((1.7, 1.0), (-0.3, 0.0), (True, 0.0), (SampleText.TITLE, 0.0), (1, 1.0)):
            with self.subTest(value=value):
                item = self.factory.build(SampleData.raw_item(confidence=value), self.zone)
                assert item is not None
                self.assertEqual(expected, item.confidence)

    def test_text_fields_are_trimmed_and_capped(self) -> None:
        long_title = SampleText.LONG_CHARACTER * (Limit.MAX_TITLE_CHARS + 50)
        item = self.factory.build(SampleData.raw_item(title=long_title), self.zone)
        assert item is not None
        self.assertEqual(Limit.MAX_TITLE_CHARS, len(item.title))
        padded = self.factory.build(SampleData.raw_item(title=SampleText.PADDED_TITLE), self.zone)
        assert padded is not None
        self.assertEqual(SampleText.TITLE, padded.title)
