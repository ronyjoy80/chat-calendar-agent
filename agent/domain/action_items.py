"""Turns one of the model's raw "create" items into a checked ActionItem."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from zoneinfo import ZoneInfo

from agent.constants.categories import Intent
from agent.constants.gemini import ExtractionField
from agent.constants.limits import Limit
from agent.domain.models import ActionItem
from agent.domain.raw_fields import RawFieldReader


class ActionItemFactory:
    """Builds an ActionItem (a new event) from the model's raw item; anything malformed is dropped instead of reaching your calendar.

    Times without a zone are read in your time zone. When a start time is known the
    item is timed and its date-only field is ignored.
    """

    def __init__(self, fields: RawFieldReader | None = None) -> None:
        self._fields = fields or RawFieldReader()

    def build(self, raw: Mapping[str, Any], zone: ZoneInfo) -> ActionItem | None:
        """Build one item, or return None when it is not a new event to schedule."""
        if raw.get(ExtractionField.INTENT) != Intent.CREATE:
            return None
        fields = self._fields
        title = fields.text(raw.get(ExtractionField.TITLE), Limit.MAX_TITLE_CHARS)
        if title is None:
            return None
        start = fields.moment(raw.get(ExtractionField.START), zone)
        return ActionItem(
            title=title,
            category=fields.category(raw.get(ExtractionField.CATEGORY)),
            urgent=raw.get(ExtractionField.URGENT) is True,
            start=start,
            end=fields.moment(raw.get(ExtractionField.END), zone) if start is not None else None,
            day=None if start is not None else fields.day(raw.get(ExtractionField.DATE)),
            location=fields.text(raw.get(ExtractionField.LOCATION), Limit.MAX_TITLE_CHARS),
            notes=fields.text(raw.get(ExtractionField.NOTES), Limit.MAX_NOTES_CHARS),
            confidence=fields.confidence(raw.get(ExtractionField.CONFIDENCE)),
        )
