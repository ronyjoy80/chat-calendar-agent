"""The one format a message travels in from the webhook to the worker."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from agent.constants.app import Encoding
from agent.constants.categories import MessageKind
from agent.constants.errors import ErrorMessage
from agent.constants.storage import TaskField
from agent.core.errors import PermanentIntegrationError
from agent.domain.models import InboundMessage


class InboundMessageCodec:
    """Packs a message into a Cloud Task body and unpacks it in the worker, so both sides agree on one format."""

    def encode(self, message: InboundMessage) -> bytes:
        """Return the JSON bytes for `message`."""
        payload: dict[str, Any] = {
            TaskField.MESSAGE_ID: message.message_id,
            TaskField.SENDER: message.sender,
            TaskField.KIND: message.kind.value,
            TaskField.RECEIVED_AT: message.received_at.isoformat(),
            TaskField.TEXT: message.text,
            TaskField.MEDIA_ID: message.media_id,
            TaskField.MEDIA_MIME: message.media_mime,
            TaskField.BUTTON_ID: message.button_id,
            TaskField.FORWARDED: message.forwarded,
        }
        return json.dumps(payload, ensure_ascii=False).encode(Encoding.UTF8)

    def decode(self, body: bytes) -> InboundMessage:
        """Return the message in `body`; a body that cannot be read is a permanent failure."""
        try:
            payload = json.loads(body.decode(Encoding.UTF8))
            return InboundMessage(
                message_id=str(payload[TaskField.MESSAGE_ID]),
                sender=str(payload[TaskField.SENDER]),
                kind=MessageKind(payload[TaskField.KIND]),
                received_at=datetime.fromisoformat(payload[TaskField.RECEIVED_AT]),
                text=payload.get(TaskField.TEXT),
                media_id=payload.get(TaskField.MEDIA_ID),
                media_mime=payload.get(TaskField.MEDIA_MIME),
                button_id=payload.get(TaskField.BUTTON_ID),
                forwarded=payload.get(TaskField.FORWARDED) is True,
            )
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            raise PermanentIntegrationError(ErrorMessage.TASK_PAYLOAD_INVALID.format(error)) from error
