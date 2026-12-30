"""Constants cannot be changed at runtime, and every category has a valid colour."""

from __future__ import annotations

import unittest

from agent.constants.base import ConstantNamespace
from agent.constants.calendar import CategoryColour, EventColourId
from agent.constants.categories import TaskCategory
from tests.constants.values import SampleValue
from tests.support.namespaces import NamespaceMembers


class SampleConstants(ConstantNamespace):
    """A small constants class for the tests below."""

    FIRST = SampleValue.SENDER
    SECOND = SampleValue.OTHER_SENDER


class ConstantNamespaceTest(unittest.TestCase):
    """ConstantNamespaceMeta freezes constants classes."""

    def test_a_constant_cannot_be_overwritten(self) -> None:
        with self.assertRaises(AttributeError):
            SampleConstants.FIRST = SampleValue.STRANGER  # type: ignore[misc]
        self.assertEqual(SampleValue.SENDER, SampleConstants.FIRST)

    def test_a_constant_cannot_be_deleted(self) -> None:
        with self.assertRaises(AttributeError):
            del SampleConstants.FIRST

    def test_a_constants_class_cannot_be_instantiated(self) -> None:
        with self.assertRaises(TypeError):
            SampleConstants()


class CategoryColourTest(unittest.TestCase):
    """Every task category has its own valid calendar colour."""

    def test_every_category_has_a_colour(self) -> None:
        self.assertEqual(set(TaskCategory), set(CategoryColour.BY_CATEGORY))

    def test_every_colour_is_a_google_calendar_colour(self) -> None:
        valid = set(NamespaceMembers.of(EventColourId).values())
        for category, colour in CategoryColour.BY_CATEGORY.items():
            with self.subTest(category=category):
                self.assertIn(colour, valid)
        self.assertIn(CategoryColour.FALLBACK, valid)
        self.assertIn(CategoryColour.NEEDS_REVIEW, valid)

    def test_categories_do_not_share_colours_with_review(self) -> None:
        colours = list(CategoryColour.BY_CATEGORY.values())
        self.assertEqual(len(colours), len(set(colours)))
        self.assertNotIn(CategoryColour.NEEDS_REVIEW, colours)

    def test_colour_map_cannot_be_changed(self) -> None:
        with self.assertRaises(TypeError):
            CategoryColour.BY_CATEGORY[TaskCategory.WORK] = EventColourId.TOMATO  # type: ignore[index]
