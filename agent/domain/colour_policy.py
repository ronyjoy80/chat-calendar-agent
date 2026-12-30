"""Colour coding rules for calendar events."""

from __future__ import annotations

from collections.abc import Mapping

from agent.constants.calendar import CategoryColour, EventText
from agent.constants.categories import TaskCategory
from agent.constants.limits import Limit
from agent.domain.models import ActionItem, EventTiming


class ColourPolicy:
    """Picks each event's colour and title marker, so the kind of task is clear at a glance.

    Each category has its own colour. Items with no date, or that the model was unsure
    about, get the "needs review" colour instead. Urgent items get a marker in the title
    and keep their category colour.
    """

    def __init__(
        self,
        colours: Mapping[TaskCategory, str] = CategoryColour.BY_CATEGORY,
        fallback: str = CategoryColour.FALLBACK,
        review_colour: str = CategoryColour.NEEDS_REVIEW,
        min_confidence: float = Limit.MIN_CONFIDENCE,
    ) -> None:
        self._colours = colours
        self._fallback = fallback
        self._review_colour = review_colour
        self._min_confidence = min_confidence

    def needs_review(self, item: ActionItem, timing: EventTiming) -> bool:
        """True when you should look at the event: no date was given or the model was unsure."""
        return timing.needs_date or item.confidence < self._min_confidence

    def colour_for(self, item: ActionItem, timing: EventTiming) -> str:
        """Return the Google Calendar colour id for the event."""
        if self.needs_review(item, timing):
            return self._review_colour
        return self._colours.get(item.category, self._fallback)

    def title_for(self, item: ActionItem) -> str:
        """Return the event title, marked when the item is urgent."""
        return EventText.URGENT_TITLE.format(item.title) if item.urgent else item.title
