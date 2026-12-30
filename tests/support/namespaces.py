"""Lists what a constants class holds, for tests that compare whole groups of constants."""

from __future__ import annotations

from typing import Any

from agent.constants.base import ConstantNamespaceMeta


class NamespaceMembers:
    """Reads every constant of a ConstantNamespace, so a test can check none is missing."""

    @staticmethod
    def of(namespace: ConstantNamespaceMeta) -> dict[str, Any]:
        """Return the constants of `namespace` by name, in the order they were written."""
        return {name: value for name, value in vars(namespace).items() if name.isupper()}
