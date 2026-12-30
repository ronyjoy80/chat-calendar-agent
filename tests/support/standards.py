"""Reads the project's Python files and reports where they break the coding standards."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

from tests.constants.standards import StandardsScope, StandardsText


@dataclass(frozen=True, slots=True)
class SourceFile:
    """One Python file of the project, read once: where it is, its bytes, its text and its syntax tree."""

    relative: str
    parts: tuple[str, ...]
    raw: bytes
    text: str
    tree: ast.Module

    @classmethod
    def from_bytes(cls, parts: tuple[str, ...], raw: bytes) -> SourceFile:
        """Build a SourceFile from a path (as parts) and the file's bytes."""
        relative = StandardsScope.PATH_SEPARATOR.join(parts)
        text = raw.decode(StandardsScope.SOURCE_ENCODING)
        return cls(relative=relative, parts=parts, raw=raw, text=text, tree=ast.parse(text, filename=relative))

    @property
    def line_count(self) -> int:
        """Number of lines in the file."""
        return len(self.text.splitlines())

    @property
    def may_hold_literals(self) -> bool:
        """True for files inside agent/constants or tests/constants, the only places strings may be written."""
        return any(self.parts[: len(package)] == package for package in StandardsScope.CONSTANT_PACKAGES)

    @property
    def is_product(self) -> bool:
        """True for the agent and its tools, False for the tests."""
        return self.parts[0] in StandardsScope.PRODUCT_ROOTS


class SourceTree:
    """Finds and reads every Python file the coding standards apply to (agent/, tools/, tests/ and main.py)."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def files(self) -> list[SourceFile]:
        """Return every Python file, sorted by path."""
        paths = [self._root / name for name in StandardsScope.ROOT_FILES]
        for folder in StandardsScope.SOURCE_DIRS:
            paths.extend((self._root / folder).rglob(StandardsScope.PYTHON_GLOB))
        kept = [path for path in paths if not set(path.relative_to(self._root).parts) & StandardsScope.SKIPPED_PARTS]
        return [SourceFile.from_bytes(path.relative_to(self._root).parts, path.read_bytes()) for path in sorted(kept)]


class DocstringFinder:
    """Picks out the docstring nodes of a module, so the literal rule can allow them."""

    OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)

    def node_ids(self, tree: ast.Module) -> set[int]:
        """Return the id() of every docstring Constant node in the tree."""
        found: set[int] = set()
        for node in ast.walk(tree):
            if isinstance(node, self.OWNERS) and self.docstring_node(node) is not None:
                found.add(id(self.docstring_node(node)))
        return found

    def docstring_node(
        self, node: ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef
    ) -> ast.Constant | None:
        """Return the docstring node of a module, class or function, or None."""
        if not node.body:
            return None
        first = node.body[0]
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
            return first.value
        return None


class LiteralCollector(ast.NodeVisitor):
    """Walks one file and records every string, bytes or f-string literal that is not a docstring."""

    def __init__(self, source: SourceFile, docstrings: set[int]) -> None:
        self._source = source
        self._docstrings = docstrings
        self.violations: list[str] = []

    def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
        # The parts of an f-string are Constant nodes too; report the f-string once and stop here.
        self.violations.append(StandardsText.F_STRING.format(self._source.relative, node.lineno))

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, (str, bytes)) and id(node) not in self._docstrings:
            self.violations.append(StandardsText.STRING_LITERAL.format(self._source.relative, node.lineno))


class StandardsInspector:
    """Applies each coding rule to the project's files and returns what breaks it, one line per finding."""

    def __init__(self, docstrings: DocstringFinder | None = None) -> None:
        self._docstrings = docstrings or DocstringFinder()

    def long_files(self, files: list[SourceFile]) -> list[str]:
        """Files with 600 lines or more."""
        return [
            StandardsText.TOO_LONG.format(source.relative, source.line_count, StandardsScope.MAX_FILE_LINES)
            for source in files
            if source.line_count >= StandardsScope.MAX_FILE_LINES
        ]

    def module_functions(self, files: list[SourceFile]) -> list[str]:
        """Functions or lambdas defined at module level instead of inside a class."""
        found: list[str] = []
        for source in files:
            for node in source.tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    found.append(StandardsText.MODULE_FUNCTION.format(source.relative, node.lineno, node.name))
                elif isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Lambda):
                    found.append(StandardsText.MODULE_LAMBDA.format(source.relative, node.lineno))
        return found

    def string_literals(self, files: list[SourceFile]) -> list[str]:
        """String, bytes and f-string literals outside the constants packages (docstrings allowed)."""
        found: list[str] = []
        for source in files:
            if source.may_hold_literals:
                continue
            collector = LiteralCollector(source, self._docstrings.node_ids(source.tree))
            collector.visit(source.tree)
            found.extend(collector.violations)
        return found

    def classes_without_docstrings(self, files: list[SourceFile]) -> list[str]:
        """Classes that do not say what they are for."""
        found: list[str] = []
        for source in files:
            for node in ast.walk(source.tree):
                if isinstance(node, ast.ClassDef) and self._docstrings.docstring_node(node) is None:
                    found.append(StandardsText.CLASS_DOCSTRING.format(source.relative, node.lineno, node.name))
        return found

    def modules_without_docstrings(self, files: list[SourceFile]) -> list[str]:
        """Modules with no docstring at the top."""
        return [
            StandardsText.MODULE_DOCSTRING.format(source.relative)
            for source in files
            if self._docstrings.docstring_node(source.tree) is None
        ]

    def byte_order_marks(self, files: list[SourceFile]) -> list[str]:
        """Files saved with a UTF-8 byte order mark (some Windows tools add one)."""
        return [
            StandardsText.BYTE_ORDER_MARK.format(source.relative)
            for source in files
            if source.raw.startswith(StandardsScope.BYTE_ORDER_MARK)
        ]
