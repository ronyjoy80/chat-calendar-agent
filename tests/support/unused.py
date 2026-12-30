"""Finds classes, methods and constants of the agent that nothing in the agent uses."""

from __future__ import annotations

import ast
from collections.abc import Iterator

from tests.constants.standards import StandardsScope, StandardsText
from tests.support.standards import SourceFile


class NameUseCollector(ast.NodeVisitor):
    """Records every name the code reads; an import or a definition alone does not count as a use."""

    def __init__(self) -> None:
        self.used: set[str] = set()

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load):
            self.used.add(node.id)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if isinstance(node.ctx, ast.Load):
            self.used.add(node.attr)
        self.generic_visit(node)


class UnusedDefinitionFinder:
    """Reports definitions in agent/, tools/ and main.py that only the tests use, or nobody does.

    A class with a decorator is used through its registry, enum members are used through their
    enum, and a few methods are called by Python's own libraries; those are left out.
    """

    def unused(self, files: list[SourceFile]) -> list[str]:
        """Return one line per unused class, method or constant."""
        product = [source for source in files if source.is_product]
        collector = NameUseCollector()
        for source in product:
            collector.visit(source.tree)
        return [
            StandardsText.UNUSED.format(source.relative, line, name)
            for source in product
            for name, line in self._definitions(source.tree)
            if name not in collector.used
        ]

    def _definitions(self, tree: ast.Module) -> Iterator[tuple[str, int]]:
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            if not node.decorator_list or self._is_dataclass(node):
                yield node.name, node.lineno
            for item in node.body:
                yield from self._members(node, item)

    def _members(self, owner: ast.ClassDef, item: ast.stmt) -> Iterator[tuple[str, int]]:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            special = item.name.startswith(StandardsScope.DUNDER) or item.name in StandardsScope.CALLED_BY_LIBRARIES
            if not special:
                yield item.name, item.lineno
        elif isinstance(item, ast.Assign) and not self._is_enum(owner):
            for target in item.targets:
                if isinstance(target, ast.Name) and target.id not in StandardsScope.CALLED_BY_LIBRARIES:
                    yield target.id, item.lineno

    def _is_enum(self, node: ast.ClassDef) -> bool:
        return any(isinstance(base, ast.Name) and base.id in StandardsScope.ENUM_BASES for base in node.bases)

    def _is_dataclass(self, node: ast.ClassDef) -> bool:
        names = (part for decorator in node.decorator_list for part in ast.walk(decorator))
        return any(isinstance(part, ast.Name) and part.id == StandardsScope.DATACLASS for part in names)
