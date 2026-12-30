"""Safe readers for single fields of the model's raw JSON answer."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo

from agent.constants.categories import TaskCategory
from agent.constants.limits import Limit


class RawFieldReader:
    """Reads one field of the model's answer, giving None (or a safe default) for anything malformed instead of failing."""

    def text(self, value: Any, limit: int) -> str | None:
        """Trimmed text cut to `limit` characters, or None when empty or not text."""
        if not isinstance(value, str):
            return None
        cleaned = value.strip()
        return cleaned[:limit] if cleaned else None

    def choice(self, value: Any, allowed: type[StrEnum]) -> Any:
        """The member of `allowed` named by `value`, or None."""
        try:
            return allowed(value)
        except ValueError:
            return None

    def category(self, value: Any) -> TaskCategory:
        """The task category, `personal` when unknown."""
        return self.choice(value, TaskCategory) or TaskCategory.PERSONAL

    def moment(self, value: Any, zone: ZoneInfo) -> datetime | None:
        """A zone-aware time; a time without a zone is read in `zone`, one with a zone is converted to it."""
        if not isinstance(value, str):
            return None
        try:
            moment = datetime.fromisoformat(value.strip())
        except ValueError:
            return None
        if moment.tzinfo is None:
            return moment.replace(tzinfo=zone)
        return moment.astimezone(zone)

    def day(self, value: Any) -> date | None:
        """A date from "YYYY-MM-DD", or None."""
        if not isinstance(value, str):
            return None
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            return None

    def confidence(self, value: Any) -> float:
        """A number kept between 0 and 1; anything else counts as 0."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return Limit.CONFIDENCE_FLOOR
        return min(max(float(value), Limit.CONFIDENCE_FLOOR), Limit.CONFIDENCE_CEILING)

    def texts(self, value: Any, limit: int, count: int) -> tuple[str, ...]:
        """Up to `count` non-empty texts from a list, each cut to `limit` characters."""
        if not isinstance(value, list):
            return ()
        cleaned = (self.text(entry, limit) for entry in value)
        return tuple(entry for entry in cleaned if entry is not None)[:count]
