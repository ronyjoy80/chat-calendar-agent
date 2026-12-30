"""Reads Telegram's updates into InboundMessages."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from agent.adapters.telegram.ids import TelegramId, TelegramMessageRef
from agent.constants.app import Encoding
from agent.constants.categories import MessageKind
from agent.constants.errors import ErrorMessage
from agent.constants.http import HttpStatus
from agent.constants.telegram import TelegramCommand, TelegramField, TelegramValue
from agent.core.errors import WebhookRejected
from agent.domain.models import InboundMessage, WebhookBatch
from agent.ports.webhook import WebhookParser


class TelegramUpdateParser(WebhookParser):
    """Pulls your message (text, voice note, /start or a tap) out of a Telegram update.

    Only private chats are read: in a group the bot would show your calendar to others. Kinds
    of message the agent does not handle (photos, stickers, locations...) come out as
    UNSUPPORTED so you still get an answer.
    """

    def parse(self, body: bytes) -> WebhookBatch:
        """Return the message in one update, if it holds one."""
        try:
            update = json.loads(body.decode(Encoding.UTF8))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise WebhookRejected(ErrorMessage.PAYLOAD_NOT_JSON, HttpStatus.BAD_REQUEST) from error
        message = self.message(update) if isinstance(update, Mapping) else None
        return WebhookBatch(messages=() if message is None else (message,), status_updates=0)

    def message(self, update: Mapping[str, Any]) -> InboundMessage | None:
        """The message or tap in `update`, or None when there is none to act on."""
        tap = self._section(update, TelegramField.CALLBACK_QUERY)
        if tap:
            return self._tap(tap)
        return self._typed(self._section(update, TelegramField.MESSAGE))

    def _typed(self, raw: Mapping[str, Any]) -> InboundMessage | None:
        ref = self._place(raw)
        sender = self._sender(raw)
        if ref is None or sender is None:
            return None
        text = raw.get(TelegramField.TEXT)
        audio = self._section(raw, TelegramField.VOICE) or self._section(raw, TelegramField.AUDIO)
        file_id = audio.get(TelegramField.FILE_ID)
        kind = MessageKind.UNSUPPORTED
        media_id = media_mime = None
        if isinstance(text, str) and text.strip():
            kind = MessageKind.WELCOME if text.split()[0] in TelegramCommand.WELCOME else MessageKind.TEXT
        elif isinstance(file_id, str) and file_id:
            kind = MessageKind.AUDIO
            media_id = TelegramId.of(file_id)
            media_mime = audio.get(TelegramField.MIME_TYPE)
        return InboundMessage(
            message_id=TelegramId.of_message(ref),
            sender=sender,
            kind=kind,
            received_at=self._received_at(raw.get(TelegramField.DATE)),
            text=text if kind is MessageKind.TEXT else None,
            media_id=media_id,
            media_mime=media_mime,
            forwarded=TelegramField.FORWARD_ORIGIN in raw,
        )

    def _tap(self, raw: Mapping[str, Any]) -> InboundMessage | None:
        # The tapped message is the bot's own; the person who tapped is in the callback query itself.
        place = self._place(self._section(raw, TelegramField.MESSAGE))
        sender = self._sender(raw)
        callback_id = raw.get(TelegramField.ID)
        button_id = raw.get(TelegramField.DATA)
        if place is None or sender is None or not isinstance(callback_id, str) or not isinstance(button_id, str):
            return None
        return InboundMessage(
            message_id=TelegramId.of_message(TelegramMessageRef(place.chat_id, place.message_id, callback_id)),
            sender=sender,
            kind=MessageKind.BUTTON_REPLY,
            # A callback query carries no time of its own.
            received_at=datetime.now(timezone.utc),
            button_id=button_id,
        )

    def _place(self, raw: Mapping[str, Any]) -> TelegramMessageRef | None:
        chat = self._section(raw, TelegramField.CHAT)
        chat_id = chat.get(TelegramField.ID)
        message_id = raw.get(TelegramField.MESSAGE_ID)
        if chat.get(TelegramField.TYPE) != TelegramValue.PRIVATE_CHAT:
            return None
        if not isinstance(chat_id, int) or not isinstance(message_id, int):
            return None
        return TelegramMessageRef(chat_id, message_id)

    def _sender(self, raw: Mapping[str, Any]) -> str | None:
        user_id = self._section(raw, TelegramField.FROM).get(TelegramField.ID)
        return TelegramId.of(user_id) if isinstance(user_id, int) else None

    def _received_at(self, seconds: Any) -> datetime:
        # Fall back to "now" rather than drop the message.
        try:
            return datetime.fromtimestamp(int(seconds), tz=timezone.utc)
        except (TypeError, ValueError, OverflowError, OSError):
            return datetime.now(timezone.utc)

    def _section(self, raw: Mapping[str, Any], key: str) -> Mapping[str, Any]:
        value = raw.get(key)
        return value if isinstance(value, Mapping) else {}
