"""Firestore implementation of the MessageLedger port."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from datetime import timedelta, timezone
from typing import Any

from google.api_core import exceptions as google_exceptions
from google.cloud import firestore

from agent.adapters.google_errors import GoogleApiErrorMapper
from agent.constants.app import Encoding, Separator
from agent.constants.categories import LedgerStatus
from agent.constants.limits import Limit
from agent.constants.storage import FirestoreCollection, LedgerField
from agent.domain.clock import Clock
from agent.domain.models import InboundMessage, LedgerRecord
from agent.ports.ledger import MessageLedger


class FirestoreMessageLedger(MessageLedger):
    """Remembers every message taken in (to skip Meta's repeat deliveries) and the events it created (for Undo); records expire after 30 days.

    Document ids are the SHA-256 of the WhatsApp message id, because message ids may hold
    characters Firestore does not allow in ids. `expires_at` drives Firestore's TTL policy.
    """

    def __init__(
        self,
        client: firestore.Client,
        clock: Clock,
        errors: GoogleApiErrorMapper,
        ttl: timedelta | None = None,
    ) -> None:
        self._collection = client.collection(FirestoreCollection.MESSAGES)
        self._clock = clock
        self._errors = errors
        self._ttl = ttl or timedelta(days=Limit.LEDGER_TTL_DAYS)

    def claim(self, message: InboundMessage) -> bool:
        now = self._clock.now(timezone.utc)
        document = {
            LedgerField.MESSAGE_ID: message.message_id,
            LedgerField.SENDER: message.sender,
            LedgerField.KIND: message.kind.value,
            LedgerField.STATUS: LedgerStatus.QUEUED.value,
            LedgerField.RECEIVED_AT: message.received_at,
            LedgerField.UPDATED_AT: now,
            LedgerField.EXPIRES_AT: now + self._ttl,
        }
        try:
            # create() fails when the document exists, which makes the claim atomic.
            self._document(message.message_id).create(document)
        except google_exceptions.AlreadyExists:
            return False
        except google_exceptions.GoogleAPIError as error:
            raise self._errors.map(error) from error
        return True

    def release(self, message_id: str) -> None:
        self._call(self._document(message_id).delete)

    def record_events(self, message_id: str, event_ids: Sequence[str]) -> None:
        self._update(message_id, {LedgerField.EVENT_IDS: list(event_ids)})

    def mark(self, message_id: str, status: LedgerStatus) -> None:
        self._update(message_id, {LedgerField.STATUS: status.value})

    def record(self, message_id: str) -> LedgerRecord | None:
        snapshot = self._call(self._document(message_id).get)
        if not snapshot.exists:
            return None
        data = snapshot.to_dict() or {}
        try:
            status = LedgerStatus(data.get(LedgerField.STATUS))
        except ValueError:
            status = LedgerStatus.FAILED
        return LedgerRecord(
            message_id=str(data.get(LedgerField.MESSAGE_ID, message_id)),
            sender=str(data.get(LedgerField.SENDER, Separator.EMPTY)),
            status=status,
            event_ids=tuple(str(event_id) for event_id in data.get(LedgerField.EVENT_IDS) or ()),
        )

    def _update(self, message_id: str, fields: dict[str, Any]) -> None:
        fields[LedgerField.UPDATED_AT] = self._clock.now(timezone.utc)
        self._call(self._document(message_id).set, fields, merge=True)

    def _call(self, operation: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            return operation(*args, **kwargs)
        except google_exceptions.GoogleAPIError as error:
            raise self._errors.map(error) from error

    def _document(self, message_id: str) -> Any:
        key = hashlib.sha256(message_id.encode(Encoding.UTF8)).hexdigest()
        return self._collection.document(key)
