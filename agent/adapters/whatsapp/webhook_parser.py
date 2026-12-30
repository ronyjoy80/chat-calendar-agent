"""Reads Meta's webhook JSON into InboundMessages."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from agent.constants.app import Encoding, Separator
from agent.constants.categories import MessageKind
from agent.constants.errors import ErrorMessage
from agent.constants.http import HttpStatus
from agent.constants.whatsapp import WhatsAppField, WhatsAppMessageType, WhatsAppValue
from agent.core.errors import WebhookRejected
from agent.domain.models import DeliveryFailure, InboundMessage, WebhookBatch
from agent.domain.phone import PhoneNumber
from agent.ports.webhook import WebhookParser


@dataclass(frozen=True, slots=True)
class MessageContent:
    """The kind of a message and the one piece of content the agent uses from it."""

    kind: MessageKind
    text: str | None = None
    media_id: str | None = None
    media_mime: str | None = None
    button_id: str | None = None


class WebhookPayloadParser(WebhookParser):
    """Pulls your messages (text, voice notes, button and list taps) out of Meta's webhook JSON; delivery-status updates are only counted.

    Message types the agent does not handle (images, stickers, locations...) come out as
    UNSUPPORTED so the user still gets an answer.
    """

    def __init__(self) -> None:
        self._readers: dict[str, Callable[[Mapping[str, Any]], MessageContent]] = {
            WhatsAppMessageType.TEXT: self._text,
            WhatsAppMessageType.AUDIO: self._audio,
            WhatsAppMessageType.INTERACTIVE: self._interactive,
        }

    def parse(self, body: bytes) -> WebhookBatch:
        """Return the messages and status-update count in one webhook body."""
        try:
            data = json.loads(body.decode(Encoding.UTF8))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise WebhookRejected(ErrorMessage.PAYLOAD_NOT_JSON, HttpStatus.BAD_REQUEST) from error
        if not isinstance(data, Mapping) or data.get(WhatsAppField.OBJECT) != WhatsAppValue.OBJECT_WABA:
            return WebhookBatch(messages=(), status_updates=0)
        messages: list[InboundMessage] = []
        failures: list[DeliveryFailure] = []
        status_updates = 0
        for value in self._values(data):
            statuses = self._list(value.get(WhatsAppField.STATUSES))
            status_updates += len(statuses)
            failures.extend(failure for status in statuses for failure in self._failures(status))
            for raw in self._list(value.get(WhatsAppField.MESSAGES)):
                message = self._message(raw)
                if message is not None:
                    messages.append(message)
        return WebhookBatch(messages=tuple(messages), status_updates=status_updates, failures=tuple(failures))

    def _failures(self, status: Any) -> Iterator[DeliveryFailure]:
        # Meta accepts a reply first and reports a failed delivery only here, later.
        if not isinstance(status, Mapping) or status.get(WhatsAppField.STATUS) != WhatsAppValue.STATUS_FAILED:
            return
        for error in self._list(status.get(WhatsAppField.ERRORS)):
            if not isinstance(error, Mapping):
                continue
            error_data = error.get(WhatsAppField.ERROR_DATA)
            details = error_data.get(WhatsAppField.DETAILS) if isinstance(error_data, Mapping) else None
            yield DeliveryFailure(
                code=str(error.get(WhatsAppField.CODE, Separator.EMPTY)),
                title=str(error.get(WhatsAppField.TITLE) or Separator.EMPTY),
                details=str(details or Separator.EMPTY),
            )

    def _values(self, data: Mapping[str, Any]) -> Iterator[Mapping[str, Any]]:
        for entry in self._list(data.get(WhatsAppField.ENTRY)):
            if not isinstance(entry, Mapping):
                continue
            for change in self._list(entry.get(WhatsAppField.CHANGES)):
                if not isinstance(change, Mapping) or change.get(WhatsAppField.FIELD) != WhatsAppField.MESSAGES:
                    continue
                value = change.get(WhatsAppField.VALUE)
                if isinstance(value, Mapping):
                    yield value

    def _message(self, raw: Any) -> InboundMessage | None:
        if not isinstance(raw, Mapping):
            return None
        message_id = raw.get(WhatsAppField.ID)
        sender = raw.get(WhatsAppField.FROM)
        if not isinstance(message_id, str) or not isinstance(sender, str):
            return None
        reader = self._readers.get(raw.get(WhatsAppField.TYPE), self._unsupported)
        content = reader(raw)
        return InboundMessage(
            message_id=message_id,
            sender=PhoneNumber.normalize(sender),
            kind=content.kind,
            received_at=self._received_at(raw.get(WhatsAppField.TIMESTAMP)),
            text=content.text,
            media_id=content.media_id,
            media_mime=content.media_mime,
            button_id=content.button_id,
            forwarded=self._forwarded(raw),
        )

    def _text(self, raw: Mapping[str, Any]) -> MessageContent:
        body = self._section(raw, WhatsAppField.TEXT).get(WhatsAppField.BODY)
        if not isinstance(body, str) or not body.strip():
            return self._unsupported(raw)
        return MessageContent(kind=MessageKind.TEXT, text=body)

    def _audio(self, raw: Mapping[str, Any]) -> MessageContent:
        audio = self._section(raw, WhatsAppField.AUDIO)
        media_id = audio.get(WhatsAppField.ID)
        if not isinstance(media_id, str) or not media_id:
            return self._unsupported(raw)
        mime = audio.get(WhatsAppField.MIME_TYPE)
        return MessageContent(
            kind=MessageKind.AUDIO,
            media_id=media_id,
            media_mime=mime if isinstance(mime, str) else None,
        )

    def _interactive(self, raw: Mapping[str, Any]) -> MessageContent:
        # A reply-button tap and a list-row pick both carry the id the agent gave them.
        interactive = self._section(raw, WhatsAppField.INTERACTIVE)
        reply = interactive.get(WhatsAppField.BUTTON_REPLY) or interactive.get(WhatsAppField.LIST_REPLY)
        button_id = reply.get(WhatsAppField.ID) if isinstance(reply, Mapping) else None
        if not isinstance(button_id, str) or not button_id:
            return self._unsupported(raw)
        return MessageContent(kind=MessageKind.BUTTON_REPLY, button_id=button_id)

    def _unsupported(self, raw: Mapping[str, Any]) -> MessageContent:
        return MessageContent(kind=MessageKind.UNSUPPORTED)

    def _forwarded(self, raw: Mapping[str, Any]) -> bool:
        context = self._section(raw, WhatsAppField.CONTEXT)
        return (
            context.get(WhatsAppField.FORWARDED) is True
            or context.get(WhatsAppField.FREQUENTLY_FORWARDED) is True
        )

    def _received_at(self, timestamp: Any) -> datetime:
        # Meta sends epoch seconds as a string; fall back to "now" rather than drop the message.
        try:
            return datetime.fromtimestamp(int(timestamp), tz=timezone.utc)
        except (TypeError, ValueError, OverflowError, OSError):
            return datetime.now(timezone.utc)

    def _section(self, raw: Mapping[str, Any], key: str) -> Mapping[str, Any]:
        value = raw.get(key)
        return value if isinstance(value, Mapping) else {}

    def _list(self, value: Any) -> list[Any]:
        return value if isinstance(value, list) else []
