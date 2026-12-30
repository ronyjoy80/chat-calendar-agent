"""Proves the unused check catches a class, method or constant nothing uses, and leaves used ones alone."""

from __future__ import annotations

import unittest

from agent.constants.app import Encoding
from tests.constants.standards import StandardsSample
from tests.support.standards import SourceFile
from tests.support.unused import UnusedDefinitionFinder


class UnusedDefinitionFinderTest(unittest.TestCase):
    """UnusedDefinitionFinder on made-up modules."""

    def source(self, text: str, parts: tuple[str, ...] = StandardsSample.PARTS) -> SourceFile:
        return SourceFile.from_bytes(parts, text.encode(Encoding.UTF8))

    def test_an_unused_class_method_or_constant_is_flagged(self) -> None:
        for text in (StandardsSample.UNUSED_CLASS, StandardsSample.UNUSED_METHOD, StandardsSample.UNUSED_CONSTANT):
            with self.subTest(text=text):
                self.assertEqual(1, len(UnusedDefinitionFinder().unused([self.source(text)])))

    def test_used_registered_and_enum_definitions_pass(self) -> None:
        for text in (StandardsSample.EVERYTHING_USED, StandardsSample.REGISTERED_CLASS, StandardsSample.ENUM_CLASS):
            with self.subTest(text=text):
                self.assertEqual([], UnusedDefinitionFinder().unused([self.source(text)]))

    def test_an_import_or_a_test_alone_is_not_a_use(self) -> None:
        others = (
            self.source(StandardsSample.IMPORT_ONLY, StandardsSample.OTHER_PARTS),
            self.source(StandardsSample.USED_BY_TEST, StandardsSample.TEST_PARTS),
        )
        for other in others:
            with self.subTest(other=other.relative):
                found = UnusedDefinitionFinder().unused([self.source(StandardsSample.UNUSED_CLASS), other])
                self.assertEqual(1, len(found))
