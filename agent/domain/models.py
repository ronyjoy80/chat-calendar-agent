"""Value objects passed between the agent's steps: messages, requests, event drafts, memory and results."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, datetime
from zoneinfo import ZoneInfo

from agent.constants.categories import ChangeKind, Intent, LedgerStatus, MessageKind, TaskCategory


@dataclass(frozen=True, slots=True)
class InboundMessage:
    """One message you sent (or forwarded) to the bot, reduced to what the agent needs."""

    message_id: str
    sender: str
    kind: MessageKind
    received_at: datetime
    text: str | None = None
    media_id: str | None = None
    media_mime: str | None = None
    button_id: str | None = None
    forwarded: bool = False


@dataclass(frozen=True, slots=True)
class DeliveryFailure:
    """Why WhatsApp could not deliver one of the agent's replies: Meta's error code, title and details (no phone number)."""

    code: str
    title: str
    details: str


@dataclass(frozen=True, slots=True)
class WebhookBatch:
    """What one webhook call from Meta carried: your messages, how many delivery-status updates, and any failed deliveries."""

    messages: tuple[InboundMessage, ...]
    status_updates: int
    failures: tuple[DeliveryFailure, ...] = ()


@dataclass(frozen=True, slots=True)
class IntakeReport:
    """What the webhook did with one call: queued, skipped as repeats, blocked senders, status updates."""

    queued: int
    duplicates: int
    blocked: int
    status_updates: int


@dataclass(frozen=True, slots=True)
class AudioClip:
    """A downloaded voice note."""

    data: bytes
    mime_type: str


@dataclass(frozen=True, slots=True)
class ReplyButton:
    """One tappable answer under a reply: the id that comes back when you tap it, and its label."""

    button_id: str
    title: str


@dataclass(frozen=True, slots=True)
class ActionItem:
    """One thing to do that was found in a message, already checked (times are zone-aware)."""

    title: str
    category: TaskCategory
    urgent: bool
    start: datetime | None
    end: datetime | None
    day: date | None
    location: str | None
    notes: str | None
    confidence: float


@dataclass(frozen=True, slots=True)
class ChangeRequest:
    """One thing a message asks for: a new event (item), a change to or removal of a remembered one (target), or a yes / no.

    For a change only the fields to change are set: a new title, a new time (start, or day
    for all day) and a new colour id.
    """

    intent: Intent
    item: ActionItem | None = None
    target: str | None = None
    title: str | None = None
    start: datetime | None = None
    end: datetime | None = None
    day: date | None = None
    colour_id: str | None = None


@dataclass(frozen=True, slots=True)
class EventTiming:
    """When an event sits in the calendar: a time range, or a whole day (possibly 'today, needs a date')."""

    start: datetime | None
    end: datetime | None
    day: date | None
    needs_date: bool

    @property
    def all_day(self) -> bool:
        """True when the event covers a whole day instead of a time range."""
        return self.day is not None


@dataclass(frozen=True, slots=True)
class EventDraft:
    """The exact calendar event to write for one action item."""

    event_id: str
    summary: str
    description: str
    location: str | None
    colour_id: str
    timing: EventTiming
    time_zone: str
    source_message_id: str


@dataclass(frozen=True, slots=True)
class CreatedEvent:
    """An event now in the calendar, with the draft it was written from."""

    event_id: str
    draft: EventDraft


@dataclass(frozen=True, slots=True)
class EventPatch:
    """What to change in an existing event; fields left as None stay as they are."""

    title: str | None = None
    colour_id: str | None = None
    timing: EventTiming | None = None


@dataclass(frozen=True, slots=True)
class MemoryEntry:
    """One event the agent added or changed for you, as it is now, and when the agent last touched it."""

    event_id: str
    title: str
    timing: EventTiming
    colour_id: str
    touched_at: datetime

    def patched(self, patch: EventPatch, now: datetime) -> MemoryEntry:
        """Return this entry after `patch`, touched at `now`."""
        return replace(
            self,
            title=patch.title or self.title,
            colour_id=patch.colour_id or self.colour_id,
            timing=patch.timing or self.timing,
            touched_at=now,
        )


@dataclass(frozen=True, slots=True)
class CalendarEntry:
    """An event already in your calendar (any event, not only the agent's), read to warn about clashes."""

    event_id: str
    title: str
    timing: EventTiming


@dataclass(frozen=True, slots=True)
class ProposedChange:
    """One change waiting for your Yes: a new event (draft), or a change (target + patch) or removal (target) of a remembered one."""

    kind: ChangeKind
    draft: EventDraft | None = None
    target: MemoryEntry | None = None
    patch: EventPatch | None = None


@dataclass(frozen=True, slots=True)
class Scratchpad:
    """What waits for your answer: either changes to confirm, or a question with possible answers.

    `message_id` is the message that led to it; Yes / No and answer buttons carry it, so an
    old button cannot act on a newer request.
    """

    message_id: str
    expires_at: datetime
    changes: tuple[ProposedChange, ...] = ()
    question: str | None = None
    options: tuple[str, ...] = ()

    @property
    def asks(self) -> bool:
        """True when this is a question rather than changes to confirm."""
        return self.question is not None

    def live(self, now: datetime) -> bool:
        """True while the answer is still awaited."""
        return now < self.expires_at


@dataclass(frozen=True, slots=True)
class ConversationState:
    """What the agent knows about its conversation with one sender: remembered events and what waits for an answer."""

    memory: tuple[MemoryEntry, ...] = ()
    scratchpad: Scratchpad | None = None

    def at(self, now: datetime) -> ConversationState:
        """Return the state as of `now`: a scratchpad past its time is no longer waiting."""
        if self.scratchpad is not None and not self.scratchpad.live(now):
            return replace(self, scratchpad=None)
        return self


@dataclass(frozen=True, slots=True)
class ExtractionRequest:
    """What the understanding engine reads: the text or the voice note, the current time and zone, and what it remembers."""

    text: str | None
    audio: AudioClip | None
    now: datetime
    zone: ZoneInfo
    memory: ConversationState = field(default_factory=ConversationState)


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    """What one message asks for, the transcript when it was a voice note, and a question when the engine was unsure."""

    requests: tuple[ChangeRequest, ...]
    transcript: str | None
    question: str | None = None
    options: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class LedgerRecord:
    """What the ledger remembers about one message: who sent it, where it stands, which events it made."""

    message_id: str
    sender: str
    status: LedgerStatus
    event_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class HandlerOutcome:
    """What handling one message produced."""

    events: tuple[CreatedEvent, ...] = ()
