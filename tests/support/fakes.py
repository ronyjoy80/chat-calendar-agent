"""In-memory stand-ins for every port, so use cases are tested without Meta, Google or the network."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, tzinfo

from agent.constants.app import Separator
from agent.constants.categories import LedgerStatus
from agent.constants.errors import ErrorMessage
from agent.core.errors import AgentError, EventGoneError
from agent.domain.clock import Clock
from agent.domain.models import (
    AudioClip,
    CalendarEntry,
    ConversationState,
    CreatedEvent,
    EventDraft,
    EventPatch,
    ExtractionRequest,
    ExtractionResult,
    InboundMessage,
    LedgerRecord,
    MemoryEntry,
    ReplyButton,
    Scratchpad,
)
from agent.ports.calendar import CalendarGateway
from agent.ports.conversation import ConversationStore
from agent.ports.extractor import ActionItemExtractor, ExtractorConfig
from agent.ports.ledger import MessageLedger
from agent.ports.messenger import Messenger
from agent.ports.queue import WorkQueue
from tests.constants.values import SampleValue
from tests.support.samples import SampleData


@dataclass(frozen=True, slots=True)
class SentReply:
    """One reply the fake messenger was asked to send."""

    to: str
    body: str
    buttons: tuple[ReplyButton, ...] = ()

    @property
    def button_ids(self) -> list[str]:
        """The ids of the reply's buttons, in order."""
        return [button.button_id for button in self.buttons]


@dataclass(frozen=True, slots=True)
class SentReaction:
    """One reaction the fake messenger was asked to put on a message."""

    to: str
    message_id: str
    emoji: str


@dataclass(slots=True)
class FakeMessenger(Messenger):
    """Records what the agent would have sent on WhatsApp; can be told to fail."""

    clip: AudioClip = field(default_factory=lambda: AudioClip(SampleValue.AUDIO_BYTES, SampleValue.MIME_OGG))
    download_error: AgentError | None = None
    send_error: AgentError | None = None
    read_error: AgentError | None = None
    replies: list[SentReply] = field(default_factory=list)
    reactions: list[SentReaction] = field(default_factory=list)
    read: list[str] = field(default_factory=list)
    downloads: list[str] = field(default_factory=list)

    def download_media(self, media_id: str) -> AudioClip:
        self.downloads.append(media_id)
        if self.download_error is not None:
            raise self.download_error
        return self.clip

    def send_text(self, to: str, body: str) -> None:
        self._fail_if_told()
        self.replies.append(SentReply(to, body))

    def send_buttons(self, to: str, body: str, buttons: Sequence[ReplyButton]) -> None:
        self._fail_if_told()
        self.replies.append(SentReply(to, body, tuple(buttons)))

    def last_body(self) -> str:
        """The text of the latest reply."""
        return self.replies[-1].body

    def react(self, to: str, message_id: str, emoji: str) -> None:
        self._fail_if_told()
        self.reactions.append(SentReaction(to, message_id, emoji))

    def mark_read(self, message_id: str) -> None:
        if self.read_error is not None:
            raise self.read_error
        self.read.append(message_id)

    def _fail_if_told(self) -> None:
        if self.send_error is not None:
            raise self.send_error


@dataclass(slots=True)
class FakeCalendar(CalendarGateway):
    """Keeps events in a dict by id; inserting an id twice keeps one event, like Google with fixed ids.

    `busy` holds other events in your calendar, returned by overlapping() when their time
    overlaps; patching an id not in `events` raises EventGoneError, like Google's 404.
    """

    insert_error: AgentError | None = None
    delete_error: AgentError | None = None
    events: dict[str, EventDraft] = field(default_factory=dict)
    deleted: list[str] = field(default_factory=list)
    patches: list[tuple[str, EventPatch]] = field(default_factory=list)
    busy: list[CalendarEntry] = field(default_factory=list)
    lookups: list[tuple[datetime, datetime]] = field(default_factory=list)

    def insert(self, draft: EventDraft) -> CreatedEvent:
        if self.insert_error is not None:
            raise self.insert_error
        self.events[draft.event_id] = draft
        return CreatedEvent(event_id=draft.event_id, draft=draft)

    def update(self, event_id: str, patch: EventPatch, time_zone: str) -> None:
        if event_id not in self.events:
            raise EventGoneError(ErrorMessage.EVENT_GONE.format(event_id))
        draft = self.events[event_id]
        self.events[event_id] = replace(
            draft,
            summary=patch.title or draft.summary,
            colour_id=patch.colour_id or draft.colour_id,
            timing=patch.timing or draft.timing,
        )
        self.patches.append((event_id, patch))

    def overlapping(self, start: datetime, end: datetime) -> tuple[CalendarEntry, ...]:
        self.lookups.append((start, end))
        return tuple(
            entry
            for entry in self.busy
            if entry.timing.start is not None
            and entry.timing.end is not None
            and entry.timing.start < end
            and entry.timing.end > start
        )

    def delete(self, event_id: str) -> None:
        if self.delete_error is not None:
            raise self.delete_error
        self.events.pop(event_id, None)
        self.deleted.append(event_id)


@dataclass(slots=True)
class FakeLedger(MessageLedger):
    """Keeps ledger records in a dict by message id."""

    records: dict[str, LedgerRecord] = field(default_factory=dict)
    released: list[str] = field(default_factory=list)
    claim_error: AgentError | None = None

    def claim(self, message: InboundMessage) -> bool:
        if self.claim_error is not None:
            raise self.claim_error
        if message.message_id in self.records:
            return False
        self.records[message.message_id] = LedgerRecord(message.message_id, message.sender, LedgerStatus.QUEUED, ())
        return True

    def release(self, message_id: str) -> None:
        self.records.pop(message_id, None)
        self.released.append(message_id)

    def record_events(self, message_id: str, event_ids: Sequence[str]) -> None:
        self.records[message_id] = replace(self._current(message_id), event_ids=tuple(event_ids))

    def mark(self, message_id: str, status: LedgerStatus) -> None:
        self.records[message_id] = replace(self._current(message_id), status=status)

    def record(self, message_id: str) -> LedgerRecord | None:
        return self.records.get(message_id)

    def status_of(self, message_id: str) -> LedgerStatus | None:
        """The stored status of a message, or None when it is unknown."""
        record = self.records.get(message_id)
        return record.status if record is not None else None

    def _current(self, message_id: str) -> LedgerRecord:
        # Like Firestore's set(merge=True): writing to an unknown message creates its record.
        return self.records.get(message_id) or LedgerRecord(message_id, Separator.EMPTY, LedgerStatus.QUEUED, ())


@dataclass(slots=True)
class FakeConversationStore(ConversationStore):
    """Keeps one ConversationState per sender in a dict."""

    states: dict[str, ConversationState] = field(default_factory=dict)

    def load(self, sender: str) -> ConversationState:
        return self.states.get(sender, ConversationState())

    def save_memory(self, sender: str, memory: Sequence[MemoryEntry]) -> None:
        self.states[sender] = replace(self.load(sender), memory=tuple(memory))

    def hold(self, sender: str, scratchpad: Scratchpad) -> None:
        self.states[sender] = replace(self.load(sender), scratchpad=scratchpad)

    def drop(self, sender: str, message_id: str) -> None:
        current = self.load(sender)
        if current.scratchpad is not None and current.scratchpad.message_id == message_id:
            self.states[sender] = replace(current, scratchpad=None)

    def waiting(self, sender: str) -> Scratchpad | None:
        """What waits for an answer from `sender`."""
        return self.load(sender).scratchpad


@dataclass(slots=True)
class FakeQueue(WorkQueue):
    """Keeps queued messages in a list; can be told to fail."""

    error: AgentError | None = None
    queued: list[InboundMessage] = field(default_factory=list)

    def enqueue(self, message: InboundMessage) -> None:
        if self.error is not None:
            raise self.error
        self.queued.append(message)


class FakeExtractor(ActionItemExtractor):
    """Answers each request with the next set result (the last one repeats), or an error, and remembers the requests."""

    def __init__(self, *results: ExtractionResult, error: AgentError | None = None) -> None:
        self.results = list(results) or [ExtractionResult(requests=(), transcript=None)]
        self.error = error
        self.requests: list[ExtractionRequest] = []

    @property
    def result(self) -> ExtractionResult:
        """The answer the next request gets."""
        return self.results[0]

    @result.setter
    def result(self, value: ExtractionResult) -> None:
        self.results = [value]

    @classmethod
    def from_config(cls, config: ExtractorConfig) -> FakeExtractor:
        return cls()

    def extract(self, request: ExtractionRequest) -> ExtractionResult:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return self.results.pop(0) if len(self.results) > 1 else self.results[0]


class FixedClock(Clock):
    """A clock stopped at Friday 4 Dec 2026, 10:00 Asia/Kolkata."""

    def __init__(self, moment: datetime | None = None) -> None:
        self._moment = moment or SampleData.now()

    def now(self, zone: tzinfo) -> datetime:
        return self._moment.astimezone(zone)
