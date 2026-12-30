"""Where the project and its test fixtures live on disk."""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from tests.constants.paths import SuitePath


class ProjectPaths:
    """Absolute paths the tests need, worked out from this file's place in tests/support."""

    ROOT: ClassVar[Path] = Path(__file__).resolve().parent.parent.parent
    FIXTURES: ClassVar[Path] = ROOT / SuitePath.TESTS / SuitePath.FIXTURES
