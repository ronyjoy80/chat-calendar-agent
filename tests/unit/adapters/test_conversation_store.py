"""The agent's memory and scratchpad in Firestore: one hashed document per sender, read back exactly."""

from __future__ import annotations

import hashlib
import unittest
from datetime import timedelta, timezone

from google.api_core import exceptions as google_exceptions

from agent.adapters.firestore.conversation_codec import ConversationCodec
from agent.adapters.firestore.conversation_store import FirestoreConversationStore
from agent.adapters.google_errors import GoogleApiErrorMapper
from agent.constants.app import Encoding
from agent.constants.calendar import EventColourId
from agent.constants.categories import ChangeKind
from agent.constants.limits import Limit
from agent.constants.storage import ConversationField, FirestoreCollection
from agent.core.errors import PermanentIntegrationError, TransientIntegrationError
from agent.domain.models import ConversationState, EventPatch, EventTiming, ProposedChange, Scratchpad
from tests.constants.adapters import GoogleSample
from tests.constants.values import SampleText, SampleTime, SampleValue
from tests.support.doubles import FakeFirestore
from tests.support.fakes import FixedClock
from tests.support.samples import SampleData


class ConversationCodecTest(unittest.TestCase):
    """What is written comes back the same; what cannot be read is left out."""

    def setUp(self) -> None:
        self.codec = ConversationCodec()
        self.expires = SampleData.now() + timedelta(hours=Limit.PENDING_HOURS)

    def round_trip(self, state: ConversationState) -> ConversationState:
        data: dict[str, object] = {ConversationField.MEMORY: self.codec.write_memory(state.memory)}
        if state.scratchpad is not None:
            data[ConversationField.PENDING] = self.codec.write_scratchpad(state.scratchpad)
        return self.codec.state(data)

    def test_memory_and_every_kind_of_change(self) -> None:
        all_day = EventTiming(None, None, SampleData.day(SampleTime.DAY), False)
        changes = (
            ProposedChange(ChangeKind.CREATE, draft=SampleData.draft()),
            ProposedChange(ChangeKind.UPDATE, target=SampleData.entry(), patch=EventPatch(colour_id=EventColourId.TOMATO)),
            ProposedChange(ChangeKind.UPDATE, target=SampleData.entry(), patch=EventPatch(timing=all_day)),
            ProposedChange(ChangeKind.DELETE, target=SampleData.entry(timing=all_day)),
        )
        state = ConversationState(
            memory=(SampleData.entry(),), scratchpad=Scratchpad(SampleValue.MESSAGE_ID, self.expires, changes=changes)
        )
        self.assertEqual(state, self.round_trip(state))

    def test_question(self) -> None:
        question = Scratchpad(
            SampleValue.MESSAGE_ID,
            self.expires,
            question=SampleText.QUESTION,
            options=(SampleText.OPTION, SampleText.OTHER_OPTION),
        )
        self.assertEqual(question, self.round_trip(ConversationState(scratchpad=question)).scratchpad)

    def test_unreadable_parts_are_left_out(self) -> None:
        entry = self.codec.write_entry(SampleData.entry())
        no_zone = dict(entry, **{ConversationField.TOUCHED_AT: SampleData.now().replace(tzinfo=None).isoformat()})
        incomplete = {ConversationField.KIND: ChangeKind.UPDATE.value, ConversationField.TARGET: entry}
        data = {
            ConversationField.MEMORY: [entry, no_zone, SampleText.TITLE],
            ConversationField.PENDING: {
                ConversationField.MESSAGE_ID: SampleValue.MESSAGE_ID,
                ConversationField.EXPIRES_AT: self.expires.isoformat(),
                ConversationField.CHANGES: [incomplete, {ConversationField.KIND: SampleText.UNKNOWN_CATEGORY}],
            },
        }
        state = self.codec.state(data)
        self.assertEqual((SampleData.entry(),), state.memory)
        self.assertIsNone(state.scratchpad)


class FirestoreConversationStoreTest(unittest.TestCase):
    """FirestoreConversationStore keeps one document per sender, renewed on every write."""

    def setUp(self) -> None:
        self.client = FakeFirestore(google_exceptions.AlreadyExists(GoogleSample.REASON))
        self.store = FirestoreConversationStore(self.client, FixedClock(), GoogleApiErrorMapper())  # type: ignore[arg-type]
        self.key = hashlib.sha256(SampleValue.SENDER.encode(Encoding.UTF8)).hexdigest()
        self.waiting = Scratchpad(SampleValue.MESSAGE_ID, SampleData.now(), question=SampleText.QUESTION)

    def test_nothing_stored_yet(self) -> None:
        self.assertEqual(ConversationState(), self.store.load(SampleValue.SENDER))
        self.assertEqual([FirestoreCollection.CONVERSATIONS], self.client.collections)

    def test_hashed_document_with_expiry(self) -> None:
        self.store.save_memory(SampleValue.SENDER, [SampleData.entry()])
        self.assertEqual([self.key], list(self.client.documents))
        document = self.client.documents[self.key]
        now = SampleData.now().astimezone(timezone.utc)
        self.assertEqual(now + timedelta(days=Limit.MEMORY_DAYS), document[ConversationField.EXPIRES_AT])
        self.assertNotIn(SampleValue.SENDER, str(document))

    def test_memory_and_scratchpad_are_kept_apart(self) -> None:
        self.store.save_memory(SampleValue.SENDER, [SampleData.entry()])
        self.store.hold(SampleValue.SENDER, self.waiting)
        self.assertEqual(ConversationState((SampleData.entry(),), self.waiting), self.store.load(SampleValue.SENDER))

    def test_drop_clears_only_the_matching_request(self) -> None:
        self.store.hold(SampleValue.SENDER, self.waiting)
        self.store.drop(SampleValue.SENDER, SampleValue.OTHER_MESSAGE_ID)
        self.assertEqual(self.waiting, self.store.load(SampleValue.SENDER).scratchpad)
        self.store.drop(SampleValue.SENDER, SampleValue.MESSAGE_ID)
        self.assertIsNone(self.store.load(SampleValue.SENDER).scratchpad)

    def test_firestore_failures_are_mapped(self) -> None:
        self.client.error = google_exceptions.ServiceUnavailable(GoogleSample.REASON)
        with self.assertRaises(TransientIntegrationError):
            self.store.load(SampleValue.SENDER)
        self.client.error = google_exceptions.PermissionDenied(GoogleSample.REASON)
        with self.assertRaises(PermanentIntegrationError):
            self.store.hold(SampleValue.SENDER, self.waiting)
