"""Messenger that answers each person in the chat app they wrote from."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from agent.constants.errors import ErrorMessage
from agent.core.errors import PermanentIntegrationError
from agent.domain.models import AudioClip, ReplyButton
from agent.ports.messenger import Messenger


class RoutingMessenger(Messenger):
    """Hands each call to the chat app whose id prefix the sender, message or voice note carries.

    The longest matching prefix wins, because WhatsApp's is empty: its ids are kept exactly as
    Meta sends them.
    """

    def __init__(self, messengers: Mapping[str, Messenger]) -> None:
        self._messengers = dict(messengers)
        self._prefixes = sorted(messengers, key=len, reverse=True)

    def download_media(self, media_id: str) -> AudioClip:
        return self._for(media_id).download_media(media_id)

    def send_text(self, to: str, body: str) -> None:
        self._for(to).send_text(to, body)

    def send_buttons(self, to: str, body: str, buttons: Sequence[ReplyButton]) -> None:
        self._for(to).send_buttons(to, body, buttons)

    def react(self, to: str, message_id: str, emoji: str) -> None:
        self._for(to).react(to, message_id, emoji)

    def mark_read(self, message_id: str) -> None:
        self._for(message_id).mark_read(message_id)

    def _for(self, address: str) -> Messenger:
        for prefix in self._prefixes:
            if address.startswith(prefix):
                return self._messengers[prefix]
        # The id is left out: it may hold a phone number or user id.
        raise PermanentIntegrationError(ErrorMessage.CHANNEL_NOT_SET_UP)
