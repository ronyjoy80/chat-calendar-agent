"""Proves the standards scan catches each kind of broken rule, so a passing scan means something."""

from __future__ import annotations

import unittest

from agent.constants.app import Encoding
from tests.constants.standards import StandardsSample, StandardsScope
from tests.support.standards import SourceFile, StandardsInspector


class StandardsInspectorTest(unittest.TestCase):
    """StandardsInspector flags made-up bad modules and passes a clean one."""

    def setUp(self) -> None:
        self.inspector = StandardsInspector()

    def sample(self, text: str, parts: tuple[str, ...] = StandardsSample.PARTS) -> list[SourceFile]:
        return [SourceFile.from_bytes(parts, text.encode(Encoding.UTF8))]

    def test_clean_module_passes_every_rule(self) -> None:
        files = self.sample(StandardsSample.CLEAN)
        self.assertEqual([], self.inspector.long_files(files))
        self.assertEqual([], self.inspector.module_functions(files))
        self.assertEqual([], self.inspector.string_literals(files))
        self.assertEqual([], self.inspector.classes_without_docstrings(files))
        self.assertEqual([], self.inspector.modules_without_docstrings(files))
        self.assertEqual([], self.inspector.byte_order_marks(files))

    def test_module_level_functions_are_flagged(self) -> None:
        for text in (StandardsSample.LOOSE_FUNCTION, StandardsSample.LOOSE_ASYNC_FUNCTION, StandardsSample.LOOSE_LAMBDA):
            with self.subTest(text=text):
                self.assertEqual(1, len(self.inspector.module_functions(self.sample(text))))

    def test_string_literals_of_every_kind_are_flagged(self) -> None:
        for text in (StandardsSample.STRING, StandardsSample.SINGLE_QUOTED, StandardsSample.BYTES):
            with self.subTest(text=text):
                self.assertEqual(1, len(self.inspector.string_literals(self.sample(text))))

    def test_an_f_string_is_flagged_once(self) -> None:
        self.assertEqual(1, len(self.inspector.string_literals(self.sample(StandardsSample.F_STRING))))

    def test_constants_packages_may_hold_strings(self) -> None:
        for parts in (StandardsSample.CONSTANTS_PARTS, StandardsSample.TEST_CONSTANTS_PARTS):
            with self.subTest(parts=parts):
                self.assertEqual([], self.inspector.string_literals(self.sample(StandardsSample.STRING, parts)))

    def test_class_without_docstring_is_flagged(self) -> None:
        files = self.sample(StandardsSample.CLASS_WITHOUT_DOCSTRING)
        self.assertEqual(1, len(self.inspector.classes_without_docstrings(files)))

    def test_module_without_docstring_is_flagged(self) -> None:
        files = self.sample(StandardsSample.NO_MODULE_DOCSTRING)
        self.assertEqual(1, len(self.inspector.modules_without_docstrings(files)))

    def test_file_at_the_line_limit_is_flagged_and_one_line_less_passes(self) -> None:
        at_limit = StandardsSample.DOCSTRING_HEAD + StandardsSample.FILLER_LINE * (StandardsScope.MAX_FILE_LINES - 1)
        under_limit = StandardsSample.DOCSTRING_HEAD + StandardsSample.FILLER_LINE * (StandardsScope.MAX_FILE_LINES - 2)
        self.assertEqual(1, len(self.inspector.long_files(self.sample(at_limit))))
        self.assertEqual([], self.inspector.long_files(self.sample(under_limit)))

    def test_byte_order_mark_is_flagged(self) -> None:
        raw = StandardsScope.BYTE_ORDER_MARK + StandardsSample.CLEAN.encode(Encoding.UTF8)
        files = [SourceFile.from_bytes(StandardsSample.PARTS, raw)]
        self.assertEqual(1, len(self.inspector.byte_order_marks(files)))
