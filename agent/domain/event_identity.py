"""Fixed calendar event ids derived from the WhatsApp message."""

from __future__ import annotations

import base64
import hashlib

from agent.constants.app import Encoding
from agent.constants.calendar import EventIdFormat, EventText


class EventIdentity:
    """Gives each event a fixed id made from the message id and the item's position, so a retried message never adds the same event twice.

    Google Calendar accepts ids of base32hex characters (0-9, a-v); a SHA-256 digest in
    lower-case base32hex is 52 such characters.
    """

    def event_id(self, message_id: str, index: int) -> str:
        """Return the event id for item number `index` of message `message_id`."""
        seed = EventText.ID_SEED.format(message_id, index).encode(Encoding.UTF8)
        digest = hashlib.sha256(seed).digest()
        encoded = base64.b32hexencode(digest).decode(Encoding.ASCII)
        return encoded.rstrip(EventIdFormat.PADDING).lower()
