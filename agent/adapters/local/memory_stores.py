"""In-memory ledger and conversation store for the local chat: they last only while it runs."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from agent.constants.app import Separator
from agent.constants.categories import LedgerStatus
from agent.domain.models import ConversationState, InboundMessage, LedgerRecord, MemoryEntry, Scratchpad
from agent.ports.conversation import ConversationStore
from agent.ports.ledger import MessageLedger


class InMemoryLedger(MessageLedger):
    """Keeps message records in a dict, the way the Firestore ledger keeps them in documents."""

    def __init__(self) -> None:
        self._records: dict[str, LedgerRecord] = {}

    def claim(self, message: InboundMessage) -> bool:
        if message.message_id in self._records:
            return False
        self._records[message.message_id] = LedgerRecord(message.message_id, message.sender, LedgerStatus.QUEUED, ())
        return True

    def release(self, message_id: str) -> None:
        self._records.pop(message_id, None)

    def record_events(self, message_id: str, event_ids: Sequence[str]) -> None:
        self._records[message_id] = replace(self._current(message_id), event_ids=tuple(event_ids))

    def mark(self, message_id: str, status: LedgerStatus) -> None:
        self._records[message_id] = replace(self._current(message_id), status=status)

    def record(self, message_id: str) -> LedgerRecord | None:
        return self._records.get(message_id)

    def _current(self, message_id: str) -> LedgerRecord:
        # Like Firestore's set(merge=True): writing to an unknown message creates its record.
        return self._records.get(message_id) or LedgerRecord(message_id, Separator.EMPTY, LedgerStatus.QUEUED, ())


class InMemoryConversationStore(ConversationStore):
    """Keeps each sender's memory and waiting request in a dict, the way Firestore keeps one document per sender."""

    def __init__(self) -> None:
        self._states: dict[str, ConversationState] = {}

    def load(self, sender: str) -> ConversationState:
        return self._states.get(sender, ConversationState())

    def save_memory(self, sender: str, memory: Sequence[MemoryEntry]) -> None:
        self._states[sender] = replace(self.load(sender), memory=tuple(memory))

    def hold(self, sender: str, scratchpad: Scratchpad) -> None:
        self._states[sender] = replace(self.load(sender), scratchpad=scratchpad)

    def drop(self, sender: str, message_id: str) -> None:
        current = self.load(sender)
        if current.scratchpad is not None and current.scratchpad.message_id == message_id:
            self._states[sender] = replace(current, scratchpad=None)
