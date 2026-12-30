"""Where an event goes in time, its colour and title, its fixed id, and the full draft."""

from __future__ import annotations

import re
import unittest
from datetime import timedelta

from agent.constants.calendar import CategoryColour, EventColourId, EventText
from agent.constants.categories import TaskCategory
from agent.constants.limits import Limit
from agent.domain.colour_policy import ColourPolicy
from agent.domain.event_drafts import EventDraftBuilder
from agent.domain.event_identity import EventIdentity
from agent.domain.scheduling import EventTimePolicy
from tests.constants.checks import EventIdShape
from tests.constants.values import SampleText, SampleTime, SampleValue
from tests.support.samples import SampleData


class EventTimePolicyTest(unittest.TestCase):
    """EventTimePolicy: timed, all day on a date, or all day today needing a date."""

    def setUp(self) -> None:
        self.policy = EventTimePolicy()
        self.now = SampleData.now()

    def test_timed_item_keeps_its_range(self) -> None:
        timing = self.policy.timing_for(SampleData.item(), self.now)
        self.assertEqual(SampleData.local(SampleTime.START_LOCAL), timing.start)
        self.assertEqual(SampleData.local(SampleTime.END_LOCAL), timing.end)
        self.assertFalse(timing.all_day)
        self.assertFalse(timing.needs_date)

    def test_missing_or_backwards_end_gets_the_default_length(self) -> None:
        start = SampleData.local(SampleTime.START_LOCAL)
        for end in (None, start - timedelta(hours=1), start):
            with self.subTest(end=end):
                timing = self.policy.timing_for(SampleData.item(end=end), self.now)
                self.assertEqual(start + timedelta(minutes=Limit.DEFAULT_EVENT_MINUTES), timing.end)

    def test_date_only_item_is_all_day_on_that_date(self) -> None:
        item = SampleData.item(start=None, end=None, day=SampleData.day(SampleTime.DAY))
        timing = self.policy.timing_for(item, self.now)
        self.assertTrue(timing.all_day)
        self.assertEqual(SampleData.day(SampleTime.DAY), timing.day)
        self.assertFalse(timing.needs_date)

    def test_item_with_no_date_goes_on_today_and_is_marked(self) -> None:
        timing = self.policy.timing_for(SampleData.item(start=None, end=None), self.now)
        self.assertEqual(SampleData.day(SampleTime.TODAY), timing.day)
        self.assertTrue(timing.needs_date)


class ColourPolicyTest(unittest.TestCase):
    """ColourPolicy: category colour, review colour, urgent marker."""

    def setUp(self) -> None:
        self.policy = ColourPolicy()
        self.timing = EventTimePolicy().timing_for(SampleData.item(), SampleData.now())

    def test_each_category_gets_its_colour(self) -> None:
        for category in TaskCategory:
            with self.subTest(category=category):
                item = SampleData.item(category=category)
                self.assertEqual(CategoryColour.BY_CATEGORY[category], self.policy.colour_for(item, self.timing))

    def test_unsure_items_get_the_review_colour(self) -> None:
        item = SampleData.item(confidence=Limit.MIN_CONFIDENCE - 0.1)
        self.assertEqual(CategoryColour.NEEDS_REVIEW, self.policy.colour_for(item, self.timing))

    def test_items_without_a_date_get_the_review_colour(self) -> None:
        item = SampleData.item(start=None, end=None)
        timing = EventTimePolicy().timing_for(item, SampleData.now())
        self.assertEqual(CategoryColour.NEEDS_REVIEW, self.policy.colour_for(item, timing))

    def test_urgent_items_are_marked_and_keep_their_colour(self) -> None:
        item = SampleData.item(urgent=True, category=TaskCategory.FINANCE)
        self.assertEqual(EventText.URGENT_TITLE.format(SampleText.TITLE), self.policy.title_for(item))
        self.assertEqual(EventColourId.BANANA, self.policy.colour_for(item, self.timing))
        self.assertEqual(SampleText.TITLE, self.policy.title_for(SampleData.item()))


class EventIdentityTest(unittest.TestCase):
    """EventIdentity gives fixed, Google-valid ids."""

    def setUp(self) -> None:
        self.identity = EventIdentity()

    def test_same_message_and_position_give_the_same_id(self) -> None:
        self.assertEqual(
            self.identity.event_id(SampleValue.MESSAGE_ID, 0), self.identity.event_id(SampleValue.MESSAGE_ID, 0)
        )

    def test_position_and_message_change_the_id(self) -> None:
        first = self.identity.event_id(SampleValue.MESSAGE_ID, 0)
        self.assertNotEqual(first, self.identity.event_id(SampleValue.MESSAGE_ID, 1))
        self.assertNotEqual(first, self.identity.event_id(SampleValue.OTHER_MESSAGE_ID, 0))

    def test_id_uses_only_characters_google_accepts(self) -> None:
        event_id = self.identity.event_id(SampleValue.MESSAGE_ID, 3)
        self.assertRegex(event_id, re.compile(EventIdShape.PATTERN))
        self.assertEqual(EventIdShape.LENGTH, len(event_id))


class EventDraftBuilderTest(unittest.TestCase):
    """EventDraftBuilder puts time, colour, title, notes and id together."""

    def setUp(self) -> None:
        self.builder = EventDraftBuilder(EventTimePolicy(), ColourPolicy(), EventIdentity(), SampleData.zone().key)

    def test_draft_for_a_timed_item(self) -> None:
        item = SampleData.item(notes=SampleText.NOTES, location=SampleText.LOCATION)
        draft = self.builder.build(item, SampleData.message(), 0, SampleData.now(), None)
        self.assertEqual(EventIdentity().event_id(SampleValue.MESSAGE_ID, 0), draft.event_id)
        self.assertEqual(SampleText.TITLE, draft.summary)
        self.assertEqual(EventColourId.BLUEBERRY, draft.colour_id)
        self.assertEqual(SampleText.LOCATION, draft.location)
        self.assertEqual(SampleValue.MESSAGE_ID, draft.source_message_id)
        self.assertTrue(draft.description.startswith(EventText.SOURCE_LINE))
        self.assertIn(SampleText.NOTES, draft.description)
        self.assertNotIn(EventText.REVIEW_LINE, draft.description)

    def test_draft_without_a_date_says_so(self) -> None:
        draft = self.builder.build(SampleData.item(start=None, end=None), SampleData.message(), 0, SampleData.now(), None)
        self.assertIn(EventText.NEEDS_DATE_LINE, draft.description)
        self.assertNotIn(EventText.REVIEW_LINE, draft.description)

    def test_unsure_draft_asks_for_a_check(self) -> None:
        item = SampleData.item(confidence=0.1)
        draft = self.builder.build(item, SampleData.message(), 0, SampleData.now(), None)
        self.assertIn(EventText.REVIEW_LINE, draft.description)

    def test_voice_note_transcript_goes_in_the_notes(self) -> None:
        draft = self.builder.build(
            SampleData.item(), SampleData.voice_message(), 1, SampleData.now(), SampleText.TRANSCRIPT
        )
        self.assertIn(EventText.VOICE_NOTE_LINE.format(SampleText.TRANSCRIPT), draft.description)
        self.assertEqual(EventIdentity().event_id(SampleValue.MESSAGE_ID, 1), draft.event_id)
