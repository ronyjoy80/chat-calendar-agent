"""Google Calendar implementation of the CalendarGateway port."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from google.auth import exceptions as auth_exceptions
from googleapiclient import discovery
from googleapiclient import errors as api_errors

from agent.adapters.calendar.credentials import CalendarCredentialsFactory
from agent.adapters.calendar.event_body import CalendarEventBody
from agent.adapters.calendar.event_reader import CalendarEntryReader
from agent.constants.calendar import CalendarApi, CalendarField, CalendarValue
from agent.constants.errors import ErrorMessage
from agent.constants.http import HttpStatus
from agent.constants.limits import Limit
from agent.constants.logs import LogStageName
from agent.core.config import CalendarSettings
from agent.core.decorators import LogStage, RetryOnTransient
from agent.core.errors import AgentError, EventGoneError, PermanentIntegrationError, TransientIntegrationError
from agent.domain.models import CalendarEntry, CreatedEvent, EventDraft, EventPatch
from agent.ports.calendar import CalendarGateway


class GoogleCalendarGateway(CalendarGateway):
    """Adds, changes, removes and looks up events in your Google Calendar, acting as you through the stored refresh token.

    Events carry fixed ids, so "already exists" on insert means an earlier try of the same
    message got through, and "not found" on delete means it is already gone. The
    `calendar.events` scope covers reading events too, so the clash check needs no new sign-in.
    """

    def __init__(self, service: Any, calendar_id: str, body: CalendarEventBody, reader: CalendarEntryReader) -> None:
        self._service = service
        self._calendar_id = calendar_id
        self._body = body
        self._reader = reader

    @classmethod
    def from_settings(cls, settings: CalendarSettings) -> GoogleCalendarGateway:
        """Build the gateway with the Calendar client bundled in google-api-python-client (no discovery download)."""
        credentials = CalendarCredentialsFactory(settings.credentials_json).build()
        service = discovery.build(
            CalendarApi.SERVICE_NAME,
            CalendarApi.VERSION,
            credentials=credentials,
            cache_discovery=False,
        )
        reader = CalendarEntryReader(ZoneInfo(settings.time_zone))
        return cls(service, settings.calendar_id, CalendarEventBody(), reader)

    @LogStage(LogStageName.CALENDAR_INSERT)
    @RetryOnTransient()
    def insert(self, draft: EventDraft) -> CreatedEvent:
        request = self._service.events().insert(calendarId=self._calendar_id, body=self._body.build(draft))
        created = self._execute(request, HttpStatus.ALREADY_THERE)
        if not isinstance(created, dict):
            # 409: an earlier try of the same message already added this id.
            return CreatedEvent(event_id=draft.event_id, draft=draft)
        return CreatedEvent(event_id=str(created.get(CalendarField.ID, draft.event_id)), draft=draft)

    @LogStage(LogStageName.CALENDAR_UPDATE)
    @RetryOnTransient()
    def update(self, event_id: str, patch: EventPatch, time_zone: str) -> None:
        request = self._service.events().patch(
            calendarId=self._calendar_id, eventId=event_id, body=self._body.patch(patch, time_zone)
        )
        if self._execute(request, HttpStatus.ALREADY_GONE) is None:
            raise EventGoneError(ErrorMessage.EVENT_GONE.format(event_id))

    @LogStage(LogStageName.CALENDAR_DELETE)
    @RetryOnTransient()
    def delete(self, event_id: str) -> None:
        request = self._service.events().delete(calendarId=self._calendar_id, eventId=event_id)
        self._execute(request, HttpStatus.ALREADY_GONE)

    @LogStage(LogStageName.CALENDAR_LIST)
    @RetryOnTransient()
    def overlapping(self, start: datetime, end: datetime) -> tuple[CalendarEntry, ...]:
        # Google returns events that end after timeMin and start before timeMax: exactly the overlaps.
        request = self._service.events().list(
            calendarId=self._calendar_id,
            timeMin=start.isoformat(),
            timeMax=end.isoformat(),
            singleEvents=True,
            orderBy=CalendarValue.ORDER_BY_START,
            maxResults=Limit.CLASH_LOOKUP,
        )
        answer = self._execute(request)
        return self._reader.read(answer.get(CalendarField.ITEMS) if isinstance(answer, dict) else None)

    def _execute(self, request: Any, tolerated: frozenset[int] = frozenset()) -> Any:
        """Run one prepared call; an HTTP status in `tolerated` returns None instead of failing."""
        try:
            return request.execute()
        except api_errors.HttpError as error:
            if self._status(error) in tolerated:
                return None
            raise self._http_error(error) from error
        except auth_exceptions.RefreshError as error:
            raise PermanentIntegrationError(ErrorMessage.CALENDAR_AUTH.format(error)) from error
        except (auth_exceptions.TransportError, TimeoutError, ConnectionError) as error:
            raise TransientIntegrationError(ErrorMessage.CALENDAR_UNREACHABLE.format(error)) from error

    def _status(self, error: api_errors.HttpError) -> int:
        return int(error.resp.status)

    def _http_error(self, error: api_errors.HttpError) -> AgentError:
        status = self._status(error)
        detail = str(error)[: Limit.ERROR_BODY_CHARS]
        message = ErrorMessage.CALENDAR_ERROR.format(status, detail)
        if status in HttpStatus.RETRYABLE_CLIENT_ERRORS or status >= HttpStatus.SERVER_ERROR_FLOOR:
            return TransientIntegrationError(message)
        return PermanentIntegrationError(message)
