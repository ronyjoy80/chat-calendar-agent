"""The coding standards, checked on every test run so a broken rule fails the build."""

from __future__ import annotations

import unittest
from typing import ClassVar

from tests.constants.standards import StandardsText
from tests.support.paths import ProjectPaths
from tests.support.standards import SourceFile, SourceTree, StandardsInspector
from tests.support.unused import UnusedDefinitionFinder


class CodeStandardsTest(unittest.TestCase):
    """Every Python file: under 600 lines, classes only, strings only in the constants packages, docstrings present, nothing unused."""

    files: ClassVar[list[SourceFile]]
    inspector: ClassVar[StandardsInspector]

    @classmethod
    def setUpClass(cls) -> None:
        cls.files = SourceTree(ProjectPaths.ROOT).files()
        cls.inspector = StandardsInspector()

    def test_scan_finds_the_code(self) -> None:
        self.assertTrue(self.files, StandardsText.NO_FILES)

    def test_every_file_stays_under_the_line_limit(self) -> None:
        self.assertEqual([], self.inspector.long_files(self.files))

    def test_no_function_lives_outside_a_class(self) -> None:
        self.assertEqual([], self.inspector.module_functions(self.files))

    def test_strings_live_only_in_the_constants_packages(self) -> None:
        self.assertEqual([], self.inspector.string_literals(self.files))

    def test_every_class_says_what_it_is_for(self) -> None:
        self.assertEqual([], self.inspector.classes_without_docstrings(self.files))

    def test_every_module_has_a_docstring(self) -> None:
        self.assertEqual([], self.inspector.modules_without_docstrings(self.files))

    def test_every_class_method_and_constant_is_used(self) -> None:
        self.assertEqual([], UnusedDefinitionFinder().unused(self.files))

    def test_no_file_has_a_byte_order_mark(self) -> None:
        self.assertEqual([], self.inspector.byte_order_marks(self.files))
