"""Firestore implementation of the ConversationStore port."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from datetime import timedelta, timezone
from typing import Any

from google.api_core import exceptions as google_exceptions
from google.cloud import firestore

from agent.adapters.firestore.conversation_codec import ConversationCodec
from agent.adapters.google_errors import GoogleApiErrorMapper
from agent.constants.app import Encoding
from agent.constants.limits import Limit
from agent.constants.storage import ConversationField, FirestoreCollection
from agent.domain.clock import Clock
from agent.domain.models import ConversationState, MemoryEntry, Scratchpad
from agent.ports.conversation import ConversationStore


class FirestoreConversationStore(ConversationStore):
    """Keeps one document per sender: the remembered events and the one change or question waiting; it expires 30 days after the last write.

    The document id is the SHA-256 of the phone number, so the number itself is not stored.
    Only titles, times and colours are remembered, never message text. The task queue runs
    one message at a time, so two answers never race on the same document.
    """

    def __init__(
        self,
        client: firestore.Client,
        clock: Clock,
        errors: GoogleApiErrorMapper,
        codec: ConversationCodec | None = None,
        ttl: timedelta | None = None,
    ) -> None:
        self._collection = client.collection(FirestoreCollection.CONVERSATIONS)
        self._clock = clock
        self._errors = errors
        self._codec = codec or ConversationCodec()
        self._ttl = ttl or timedelta(days=Limit.MEMORY_DAYS)

    def load(self, sender: str) -> ConversationState:
        snapshot = self._call(self._document(sender).get)
        if not snapshot.exists:
            return ConversationState()
        return self._codec.state(snapshot.to_dict() or {})

    def save_memory(self, sender: str, memory: Sequence[MemoryEntry]) -> None:
        self._update(sender, {ConversationField.MEMORY: self._codec.write_memory(memory)})

    def hold(self, sender: str, scratchpad: Scratchpad) -> None:
        self._update(sender, {ConversationField.PENDING: self._codec.write_scratchpad(scratchpad)})

    def drop(self, sender: str, message_id: str) -> None:
        current = self.load(sender).scratchpad
        if current is not None and current.message_id == message_id:
            self._update(sender, {ConversationField.PENDING: None})

    def _update(self, sender: str, fields: dict[str, Any]) -> None:
        now = self._clock.now(timezone.utc)
        fields[ConversationField.UPDATED_AT] = now
        fields[ConversationField.EXPIRES_AT] = now + self._ttl
        self._call(self._document(sender).set, fields, merge=True)

    def _call(self, operation: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            return operation(*args, **kwargs)
        except google_exceptions.GoogleAPIError as error:
            raise self._errors.map(error) from error

    def _document(self, sender: str) -> Any:
        key = hashlib.sha256(sender.encode(Encoding.UTF8)).hexdigest()
        return self._collection.document(key)
