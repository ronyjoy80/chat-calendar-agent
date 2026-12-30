"""Google Calendar: credentials from the secret, event bodies, the clash reader, and calls with safe retries."""

from __future__ import annotations

import json
import unittest

import httplib2
from google.auth import exceptions as auth_exceptions
from googleapiclient.errors import HttpError

from agent.adapters.calendar.credentials import CalendarCredentialsFactory
from agent.adapters.calendar.event_body import CalendarEventBody
from agent.adapters.calendar.event_reader import CalendarEntryReader
from agent.adapters.calendar.google_calendar import GoogleCalendarGateway
from agent.constants.app import Defaults
from agent.constants.calendar import CalendarApi, CalendarField, CalendarValue, CredentialField, EventColourId, EventText
from agent.constants.http import HttpStatus
from agent.constants.limits import Limit
from agent.core.config import CalendarSettings
from agent.core.errors import (
    ConfigurationError,
    EventGoneError,
    PermanentIntegrationError,
    TransientIntegrationError,
)
from agent.domain.colour_policy import ColourPolicy
from agent.domain.event_drafts import EventDraftBuilder
from agent.domain.event_identity import EventIdentity
from agent.domain.models import ActionItem, EventDraft, EventPatch, EventTiming
from agent.domain.scheduling import EventTimePolicy
from tests.constants.adapters import GoogleSample
from tests.constants.values import SampleText, SampleTime, SampleValue
from tests.support.doubles import FakeCalendarService, NoSleep
from tests.support.samples import SampleData


class CalendarDrafts:
    """Builds event drafts the way the scheduler does."""

    @staticmethod
    def draft(item: ActionItem | None = None) -> EventDraft:
        """The draft for `item` (by default the timed sample item)."""
        builder = EventDraftBuilder(EventTimePolicy(), ColourPolicy(), EventIdentity(), SampleData.zone().key)
        return builder.build(item or SampleData.item(), SampleData.message(), 0, SampleData.now(), None)


class ListedEvents:
    """Events as Google's events.list returns them."""

    @staticmethod
    def item(**changes: object) -> dict[str, object]:
        """The sample busy event (Sat 5 Dec 16:30-17:30 local, sent in UTC); pass fields to change."""
        item: dict[str, object] = {
            CalendarField.ID: SampleValue.BUSY_EVENT_ID,
            CalendarField.SUMMARY: SampleText.BUSY_TITLE,
            CalendarField.START: {CalendarField.DATE_TIME: GoogleSample.BUSY_START_UTC},
            CalendarField.END: {CalendarField.DATE_TIME: GoogleSample.BUSY_END_UTC},
        }
        item.update(changes)
        return item


class CalendarCredentialsFactoryTest(unittest.TestCase):
    """The secret holds the OAuth client and your refresh token."""

    def test_credentials_act_as_you_with_the_events_scope(self) -> None:
        credentials = CalendarCredentialsFactory(SampleValue.CREDENTIALS_JSON).build()
        stored = json.loads(SampleValue.CREDENTIALS_JSON)
        self.assertEqual(stored[CredentialField.REFRESH_TOKEN], credentials.refresh_token)
        self.assertEqual(stored[CredentialField.CLIENT_ID], credentials.client_id)
        self.assertEqual(CalendarApi.TOKEN_URI, credentials.token_uri)
        self.assertEqual([CalendarApi.SCOPE], list(credentials.scopes))
        self.assertIsNone(credentials.token)

    def test_broken_secrets_are_configuration_errors(self) -> None:
        stored = json.loads(SampleValue.CREDENTIALS_JSON)
        missing = {key: value for key, value in stored.items() if key != CredentialField.REFRESH_TOKEN}
        empty = {**stored, CredentialField.CLIENT_SECRET: SampleValue.BLANK.strip()}
        for secret in (SampleText.MESSAGE, json.dumps(missing), json.dumps(empty), json.dumps([stored])):
            with self.subTest(secret=secret), self.assertRaises(ConfigurationError):
                CalendarCredentialsFactory(secret).build()

    def test_gateway_builds_offline_from_settings(self) -> None:
        settings = CalendarSettings(SampleValue.CREDENTIALS_JSON, Defaults.CALENDAR_ID, Defaults.TIME_ZONE)
        self.assertIsInstance(GoogleCalendarGateway.from_settings(settings), GoogleCalendarGateway)


class CalendarEventBodyTest(unittest.TestCase):
    """The event JSON: fixed id, colour, times, and the agent's tag."""

    def test_timed_event(self) -> None:
        draft = CalendarDrafts.draft(SampleData.item(location=SampleText.LOCATION))
        body = CalendarEventBody().build(draft)
        self.assertEqual(draft.event_id, body[CalendarField.ID])
        self.assertEqual(draft.colour_id, body[CalendarField.COLOR_ID])
        self.assertEqual(SampleData.local(SampleTime.START_LOCAL).isoformat(), body[CalendarField.START][CalendarField.DATE_TIME])
        self.assertEqual(Defaults.TIME_ZONE, body[CalendarField.END][CalendarField.TIME_ZONE])
        self.assertEqual(SampleText.LOCATION, body[CalendarField.LOCATION])
        private = body[CalendarField.EXTENDED_PROPERTIES][CalendarField.PRIVATE]
        self.assertEqual(CalendarValue.SOURCE_AGENT, private[CalendarField.SOURCE])
        self.assertEqual(SampleValue.MESSAGE_ID, private[CalendarField.SOURCE_MESSAGE])

    def test_all_day_event_ends_the_next_day(self) -> None:
        item = SampleData.item(start=None, end=None, day=SampleData.day(SampleTime.SATURDAY))
        body = CalendarEventBody().build(CalendarDrafts.draft(item))
        self.assertEqual(SampleData.day(SampleTime.SATURDAY).isoformat(), body[CalendarField.START][CalendarField.DATE])
        self.assertEqual(SampleData.day(SampleTime.DAY).isoformat(), body[CalendarField.END][CalendarField.DATE])
        self.assertNotIn(CalendarField.LOCATION, body)
        self.assertNotIn(CalendarField.DATE_TIME, body[CalendarField.START])

    def test_patch_holds_only_what_changes(self) -> None:
        body = CalendarEventBody().patch(EventPatch(colour_id=EventColourId.TOMATO), Defaults.TIME_ZONE)
        self.assertEqual({CalendarField.COLOR_ID: EventColourId.TOMATO}, body)
        renamed = CalendarEventBody().patch(EventPatch(title=SampleText.NEW_TITLE), Defaults.TIME_ZONE)
        self.assertEqual({CalendarField.SUMMARY: SampleText.NEW_TITLE}, renamed)

    def test_patch_to_a_new_time_clears_the_all_day_date(self) -> None:
        body = CalendarEventBody().patch(EventPatch(timing=SampleData.timed()), Defaults.TIME_ZONE)
        start = body[CalendarField.START]
        self.assertEqual(SampleData.local(SampleTime.START_LOCAL).isoformat(), start[CalendarField.DATE_TIME])
        self.assertIsNone(start[CalendarField.DATE])
        self.assertEqual(Defaults.TIME_ZONE, body[CalendarField.END][CalendarField.TIME_ZONE])

    def test_patch_to_a_whole_day_clears_the_time(self) -> None:
        whole_day = EventTiming(None, None, SampleData.day(SampleTime.DAY), False)
        body = CalendarEventBody().patch(EventPatch(timing=whole_day), Defaults.TIME_ZONE)
        self.assertEqual(SampleData.day(SampleTime.DAY).isoformat(), body[CalendarField.START][CalendarField.DATE])
        self.assertIsNone(body[CalendarField.START][CalendarField.DATE_TIME])


class CalendarEntryReaderTest(unittest.TestCase):
    """Only busy, timed events count as clashes; times come back in your zone."""

    def setUp(self) -> None:
        self.reader = CalendarEntryReader(SampleData.zone())
        self.item = ListedEvents.item

    def test_busy_event_is_read_in_the_local_zone(self) -> None:
        (entry,) = self.reader.read([self.item()])
        self.assertEqual(SampleData.busy(), entry)
        self.assertEqual(SampleData.zone(), entry.timing.start.tzinfo)

    def test_free_declined_cancelled_and_all_day_events_are_left_out(self) -> None:
        declined = [{CalendarField.SELF: True, CalendarField.RESPONSE_STATUS: CalendarValue.DECLINED}]
        all_day = {CalendarField.DATE: GoogleSample.ALL_DAY}
        items = [
            self.item(**{CalendarField.TRANSPARENCY: CalendarValue.TRANSPARENT}),
            self.item(**{CalendarField.STATUS: CalendarValue.CANCELLED}),
            self.item(**{CalendarField.ATTENDEES: declined}),
            self.item(**{CalendarField.START: all_day, CalendarField.END: all_day}),
            self.item(**{CalendarField.START: {CalendarField.DATE_TIME: GoogleSample.NOT_A_TIME}}),
            self.item(**{CalendarField.ID: None}),
            SampleText.TITLE,
        ]
        self.assertEqual((), self.reader.read(items))
        self.assertEqual((), self.reader.read(None))

    def test_event_without_a_title_gets_a_placeholder(self) -> None:
        (entry,) = self.reader.read([self.item(**{CalendarField.SUMMARY: SampleValue.BLANK})])
        self.assertEqual(EventText.NO_TITLE, entry.title)


class GoogleCalendarGatewayTest(unittest.TestCase):
    """Inserts and deletes treat "already there" and "already gone" as done."""

    def gateway(self, *outcomes: object) -> tuple[GoogleCalendarGateway, FakeCalendarService]:
        service = FakeCalendarService(*outcomes)
        reader = CalendarEntryReader(SampleData.zone())
        return GoogleCalendarGateway(service, Defaults.CALENDAR_ID, CalendarEventBody(), reader), service

    def http_error(self, status: int) -> HttpError:
        return HttpError(httplib2.Response({GoogleSample.HTTP_STATUS_KEY: status}), bytes())

    def test_insert_returns_the_created_event(self) -> None:
        draft = CalendarDrafts.draft()
        gateway, service = self.gateway({CalendarField.ID: draft.event_id})
        with self.assertLogs():
            created = gateway.insert(draft)
        self.assertEqual(draft.event_id, created.event_id)
        self.assertEqual(Defaults.CALENDAR_ID, service.calls[0][GoogleSample.CALENDAR_ID_ARG])

    def test_insert_of_an_existing_id_counts_as_done(self) -> None:
        draft = CalendarDrafts.draft()
        gateway, _ = self.gateway(self.http_error(HttpStatus.CONFLICT))
        with self.assertLogs():
            self.assertEqual(draft.event_id, gateway.insert(draft).event_id)

    def test_insert_failures_are_sorted(self) -> None:
        cases = (
            (self.http_error(HttpStatus.SERVICE_UNAVAILABLE), TransientIntegrationError, Limit.RETRY_ATTEMPTS),
            (self.http_error(HttpStatus.TOO_MANY_REQUESTS), TransientIntegrationError, Limit.RETRY_ATTEMPTS),
            (auth_exceptions.TransportError(GoogleSample.REASON), TransientIntegrationError, Limit.RETRY_ATTEMPTS),
            (self.http_error(HttpStatus.FORBIDDEN), PermanentIntegrationError, 1),
            (auth_exceptions.RefreshError(GoogleSample.REASON), PermanentIntegrationError, 1),
        )
        for error, expected, calls in cases:
            gateway, service = self.gateway(error)
            with self.subTest(error=error), NoSleep(), self.assertLogs(), self.assertRaises(expected):
                gateway.insert(CalendarDrafts.draft())
            self.assertEqual(calls, len(service.calls))

    def test_delete_of_a_missing_event_counts_as_done(self) -> None:
        for status in (HttpStatus.NOT_FOUND, HttpStatus.GONE):
            gateway, service = self.gateway(self.http_error(status))
            with self.subTest(status=status), self.assertLogs():
                gateway.delete(GoogleSample.EVENT_ID)
            self.assertEqual(GoogleSample.EVENT_ID, service.calls[0][GoogleSample.EVENT_ID_ARG])

    def test_delete_failures_are_sorted(self) -> None:
        gateway, _ = self.gateway(self.http_error(HttpStatus.INTERNAL_ERROR))
        with NoSleep(), self.assertLogs(), self.assertRaises(TransientIntegrationError):
            gateway.delete(GoogleSample.EVENT_ID)
        gateway, _ = self.gateway(auth_exceptions.RefreshError(GoogleSample.REASON))
        with self.assertLogs(), self.assertRaises(PermanentIntegrationError):
            gateway.delete(GoogleSample.EVENT_ID)

    def test_update_patches_only_the_changes(self) -> None:
        gateway, service = self.gateway({CalendarField.ID: GoogleSample.EVENT_ID})
        with self.assertLogs():
            gateway.update(GoogleSample.EVENT_ID, EventPatch(colour_id=EventColourId.TOMATO), Defaults.TIME_ZONE)
        call = service.calls[0]
        self.assertEqual(GoogleSample.EVENT_ID, call[GoogleSample.EVENT_ID_ARG])
        self.assertEqual({CalendarField.COLOR_ID: EventColourId.TOMATO}, call[GoogleSample.BODY_ARG])

    def test_update_of_a_missing_event_says_it_is_gone(self) -> None:
        for status in (HttpStatus.NOT_FOUND, HttpStatus.GONE):
            gateway, _ = self.gateway(self.http_error(status))
            with self.subTest(status=status), self.assertLogs(), self.assertRaises(EventGoneError):
                gateway.update(GoogleSample.EVENT_ID, EventPatch(title=SampleText.NEW_TITLE), Defaults.TIME_ZONE)

    def test_update_failures_are_sorted(self) -> None:
        gateway, service = self.gateway(self.http_error(HttpStatus.SERVICE_UNAVAILABLE))
        with NoSleep(), self.assertLogs(), self.assertRaises(TransientIntegrationError):
            gateway.update(GoogleSample.EVENT_ID, EventPatch(title=SampleText.NEW_TITLE), Defaults.TIME_ZONE)
        self.assertEqual(Limit.RETRY_ATTEMPTS, len(service.calls))

    def test_overlapping_lists_the_busy_events_in_the_range(self) -> None:
        answer = {CalendarField.ITEMS: [ListedEvents.item()]}
        gateway, service = self.gateway(answer)
        timing = SampleData.timed()
        with self.assertLogs():
            entries = gateway.overlapping(timing.start, timing.end)
        self.assertEqual((SampleData.busy(),), entries)
        call = service.calls[0]
        self.assertEqual(timing.start.isoformat(), call[GoogleSample.TIME_MIN_ARG])
        self.assertEqual(timing.end.isoformat(), call[GoogleSample.TIME_MAX_ARG])

    def test_overlapping_with_an_odd_answer_finds_nothing(self) -> None:
        gateway, _ = self.gateway(SampleText.TITLE)
        timing = SampleData.timed()
        with self.assertLogs():
            self.assertEqual((), gateway.overlapping(timing.start, timing.end))
