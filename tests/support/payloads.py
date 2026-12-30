"""Builds small webhook bodies by hand, for cases the saved fixtures do not cover."""

from __future__ import annotations

import json
from typing import Any

from agent.constants.app import Encoding
from agent.constants.whatsapp import WhatsAppField, WhatsAppMessageType, WhatsAppValue
from tests.constants.paths import FixtureValue
from tests.constants.values import SampleValue


class WebhookPayloadBuilder:
    """Wraps raw message objects in Meta's webhook envelope (object -> entry -> changes -> value)."""

    def wrap(self, *messages: Any) -> bytes:
        """Return the JSON body of one delivery holding `messages`."""
        value = {WhatsAppField.MESSAGING_PRODUCT: WhatsAppValue.PRODUCT, WhatsAppField.MESSAGES: list(messages)}
        change = {WhatsAppField.FIELD: WhatsAppField.MESSAGES, WhatsAppField.VALUE: value}
        payload = {
            WhatsAppField.OBJECT: WhatsAppValue.OBJECT_WABA,
            WhatsAppField.ENTRY: [{WhatsAppField.CHANGES: [change]}],
        }
        return json.dumps(payload).encode(Encoding.UTF8)

    def message(self, message_type: str = WhatsAppMessageType.TEXT, **fields: Any) -> dict[str, Any]:
        """A message object from SENDER; extra fields are merged in (pass None to remove one)."""
        message: dict[str, Any] = {
            WhatsAppField.FROM: SampleValue.SENDER,
            WhatsAppField.ID: SampleValue.MESSAGE_ID,
            WhatsAppField.TIMESTAMP: str(FixtureValue.TIMESTAMP),
            WhatsAppField.TYPE: message_type,
        }
        for name, value in fields.items():
            if value is None:
                message.pop(name, None)
            else:
                message[name] = value
        return message
