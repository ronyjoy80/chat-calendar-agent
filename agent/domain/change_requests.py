"""Turns the model's raw JSON answer into checked ChangeRequests, and reads its question when it was unsure."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from zoneinfo import ZoneInfo

from agent.constants.calendar import ColourWordMap
from agent.constants.categories import ColourWord, Intent
from agent.constants.gemini import ExtractionField
from agent.constants.limits import Limit
from agent.domain.action_items import ActionItemFactory
from agent.domain.models import ChangeRequest, ExtractionResult
from agent.domain.raw_fields import RawFieldReader


class ChangeRequestFactory:
    """Builds one ChangeRequest per raw item: a new event, a change, a removal, or a yes / no; malformed items are dropped.

    A change keeps only what is to change (title, time, colour); a change with nothing to
    change is dropped. The target is the memory label the model chose (E1, E2...).
    """

    def __init__(self, items: ActionItemFactory | None = None, fields: RawFieldReader | None = None) -> None:
        self._fields = fields or RawFieldReader()
        self._items = items or ActionItemFactory(self._fields)

    def build_all(self, raw_items: Any, zone: ZoneInfo) -> tuple[ChangeRequest, ...]:
        """Build every valid request from a JSON list, keeping at most MAX_ITEMS_PER_MESSAGE."""
        if not isinstance(raw_items, list):
            return ()
        built = (self.build(raw, zone) for raw in raw_items if isinstance(raw, Mapping))
        requests = tuple(request for request in built if request is not None)
        return requests[: Limit.MAX_ITEMS_PER_MESSAGE]

    def build(self, raw: Mapping[str, Any], zone: ZoneInfo) -> ChangeRequest | None:
        """Build one request, or return None when there is nothing to act on."""
        intent = self._fields.choice(raw.get(ExtractionField.INTENT), Intent)
        if intent is None or intent is Intent.NONE:
            return None
        if intent is Intent.CREATE:
            item = self._items.build(raw, zone)
            return ChangeRequest(intent, item=item) if item is not None else None
        if intent in (Intent.CONFIRM, Intent.DECLINE):
            return ChangeRequest(intent)
        target = self._target(raw.get(ExtractionField.TARGET))
        if intent is Intent.DELETE:
            return ChangeRequest(intent, target=target)
        return self._update(raw, target, zone)

    def _update(self, raw: Mapping[str, Any], target: str | None, zone: ZoneInfo) -> ChangeRequest | None:
        fields = self._fields
        start = fields.moment(raw.get(ExtractionField.START), zone)
        colour = fields.choice(raw.get(ExtractionField.COLOUR), ColourWord)
        request = ChangeRequest(
            Intent.UPDATE,
            target=target,
            title=fields.text(raw.get(ExtractionField.TITLE), Limit.MAX_TITLE_CHARS),
            start=start,
            end=fields.moment(raw.get(ExtractionField.END), zone) if start is not None else None,
            day=None if start is not None else fields.day(raw.get(ExtractionField.DATE)),
            colour_id=ColourWordMap.BY_WORD.get(colour) if colour is not None else None,
        )
        nothing_to_change = request.title is None and request.start is None and request.day is None
        return None if nothing_to_change and request.colour_id is None else request

    def _target(self, value: Any) -> str | None:
        label = self._fields.text(value, Limit.MAX_LABEL_CHARS)
        return label.upper() if label is not None else None


class ExtractionAnswerReader:
    """Reads the model's whole JSON answer: the transcript, the change requests, and the question it asks when unsure.

    When the model asks a question, its requests are left out: it was not sure what you meant.
    """

    def __init__(self, requests: ChangeRequestFactory | None = None, fields: RawFieldReader | None = None) -> None:
        self._fields = fields or RawFieldReader()
        self._requests = requests or ChangeRequestFactory(fields=self._fields)

    def read(self, answer: Mapping[str, Any], zone: ZoneInfo) -> ExtractionResult:
        """Return what the answer asks for."""
        fields = self._fields
        transcript = fields.text(answer.get(ExtractionField.TRANSCRIPT), Limit.MAX_TEXT_CHARS)
        question = fields.text(answer.get(ExtractionField.QUESTION), Limit.MAX_QUESTION_CHARS)
        if question is not None:
            options = fields.texts(answer.get(ExtractionField.OPTIONS), Limit.MAX_OPTION_CHARS, Limit.MAX_OPTIONS)
            return ExtractionResult(requests=(), transcript=transcript, question=question, options=options)
        requests = self._requests.build_all(answer.get(ExtractionField.ITEMS), zone)
        return ExtractionResult(requests=requests, transcript=transcript)
