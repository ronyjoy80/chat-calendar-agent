"""Builders for the domain objects tests need, with sensible fake defaults."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from agent.constants.app import Defaults
from agent.constants.calendar import EventColourId
from agent.constants.categories import Intent, MessageKind, TaskCategory
from agent.constants.gemini import ExtractionField
from agent.domain.colour_policy import ColourPolicy
from agent.domain.event_drafts import EventDraftBuilder
from agent.domain.event_identity import EventIdentity
from agent.domain.models import (
    ActionItem,
    CalendarEntry,
    ChangeRequest,
    EventDraft,
    EventTiming,
    ExtractionResult,
    InboundMessage,
    MemoryEntry,
)
from agent.domain.scheduling import EventTimePolicy
from tests.constants.values import SampleField, SampleText, SampleTime, SampleValue


class SampleData:
    """Hands out fake messages, action items and times so each test states only what it cares about."""

    @staticmethod
    def zone() -> ZoneInfo:
        """The default time zone (Asia/Kolkata)."""
        return ZoneInfo(Defaults.TIME_ZONE)

    @classmethod
    def now(cls) -> datetime:
        """Friday 4 Dec 2026, 10:00 local time."""
        return datetime(*SampleTime.NOW, tzinfo=cls.zone())

    @classmethod
    def local(cls, parts: tuple[int, ...]) -> datetime:
        """A local time from (year, month, day, hour, minute)."""
        return datetime(*parts, tzinfo=cls.zone())

    @staticmethod
    def day(parts: tuple[int, int, int]) -> date:
        """A date from (year, month, day)."""
        return date(*parts)

    @classmethod
    def message(cls, **changes: Any) -> InboundMessage:
        """A text message from the allowed sender; pass fields to change."""
        message = InboundMessage(
            message_id=SampleValue.MESSAGE_ID,
            sender=SampleValue.SENDER,
            kind=MessageKind.TEXT,
            received_at=cls.now(),
            text=SampleText.MESSAGE,
        )
        return replace(message, **changes)

    @classmethod
    def voice_message(cls, **changes: Any) -> InboundMessage:
        """A voice note message; pass fields to change."""
        fields: dict[str, Any] = {
            SampleField.KIND: MessageKind.AUDIO,
            SampleField.TEXT: None,
            SampleField.MEDIA_ID: SampleValue.MEDIA_ID,
            SampleField.MEDIA_MIME: SampleValue.MIME_OGG,
        }
        fields.update(changes)
        return cls.message(**fields)

    @classmethod
    def item(cls, **changes: Any) -> ActionItem:
        """A confident, timed work item tomorrow 16:00-17:00; pass fields to change."""
        item = ActionItem(
            title=SampleText.TITLE,
            category=TaskCategory.WORK,
            urgent=False,
            start=cls.local(SampleTime.START_LOCAL),
            end=cls.local(SampleTime.END_LOCAL),
            day=None,
            location=None,
            notes=None,
            confidence=1.0,
        )
        return replace(item, **changes)

    @staticmethod
    def raw_item(**changes: Any) -> dict[str, Any]:
        """One item as the model returns it (JSON keys); pass keys to change or None to remove."""
        raw: dict[str, Any] = {
            ExtractionField.INTENT: Intent.CREATE.value,
            ExtractionField.TITLE: SampleText.TITLE,
            ExtractionField.CATEGORY: TaskCategory.HEALTH.value,
            ExtractionField.URGENT: False,
            ExtractionField.START: SampleTime.START_LOCAL_ISO,
            ExtractionField.END: SampleTime.END_LOCAL_ISO,
            ExtractionField.DATE: None,
            ExtractionField.LOCATION: SampleText.LOCATION,
            ExtractionField.NOTES: SampleText.NOTES,
            ExtractionField.CONFIDENCE: 0.9,
        }
        raw.update(changes)
        return raw

    @classmethod
    def timed(cls, start: tuple[int, ...] = SampleTime.START_LOCAL, end: tuple[int, ...] = SampleTime.END_LOCAL) -> EventTiming:
        """A time range from local (year, month, day, hour, minute) parts; by default Sat 5 Dec 16:00-17:00."""
        return EventTiming(start=cls.local(start), end=cls.local(end), day=None, needs_date=False)

    @classmethod
    def create(cls, **changes: Any) -> ChangeRequest:
        """A request for a new event: the sample item with `changes`."""
        return ChangeRequest(Intent.CREATE, item=cls.item(**changes))

    @staticmethod
    def result(*requests: ChangeRequest, transcript: str | None = None) -> ExtractionResult:
        """What the model found: `requests` and an optional transcript."""
        return ExtractionResult(requests=requests, transcript=transcript)

    @staticmethod
    def asking(question: str = SampleText.QUESTION, *options: str) -> ExtractionResult:
        """The model unsure: a question and its options (two sample options by default)."""
        chosen = options or (SampleText.OPTION, SampleText.OTHER_OPTION)
        return ExtractionResult(requests=(), transcript=None, question=question, options=chosen)

    @classmethod
    def entry(cls, **changes: Any) -> MemoryEntry:
        """A remembered event: the sample meeting Sat 5 Dec 16:00-17:00, Blueberry, touched now; pass fields to change."""
        entry = MemoryEntry(
            event_id=SampleValue.EVENT_ID,
            title=SampleText.TITLE,
            timing=cls.timed(),
            colour_id=EventColourId.BLUEBERRY,
            touched_at=cls.now(),
        )
        return replace(entry, **changes)

    @classmethod
    def busy(cls, **changes: Any) -> CalendarEntry:
        """An event of yours already in the calendar, Sat 5 Dec 16:30-17:30; pass fields to change."""
        entry = CalendarEntry(
            event_id=SampleValue.BUSY_EVENT_ID,
            title=SampleText.BUSY_TITLE,
            timing=cls.timed(SampleTime.BUSY_START_LOCAL, SampleTime.BUSY_END_LOCAL),
        )
        return replace(entry, **changes)

    @classmethod
    def draft(cls, **changes: Any) -> EventDraft:
        """The exact event the sample item becomes (first item of the sample message); pass fields to change."""
        builder = EventDraftBuilder(EventTimePolicy(), ColourPolicy(), EventIdentity(), cls.zone().key)
        return replace(builder.build(cls.item(), cls.message(), 0, cls.now(), None), **changes)
