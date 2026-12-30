"""Port: how the agent talks back to you in a chat app."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from agent.domain.models import AudioClip, ReplyButton


class Messenger(ABC):
    """Sends replies and reactions to your chat and fetches the voice notes you send."""

    @abstractmethod
    def download_media(self, media_id: str) -> AudioClip:
        """Fetch a voice note; raise AudioTooLongError when it is over the size cap."""

    @abstractmethod
    def send_text(self, to: str, body: str) -> None:
        """Send a plain text reply."""

    @abstractmethod
    def send_buttons(self, to: str, body: str, buttons: Sequence[ReplyButton]) -> None:
        """Send a reply with tappable answers (Yes / No, Undo, or the options of a question); a tap sends the button's id back."""

    @abstractmethod
    def react(self, to: str, message_id: str, emoji: str) -> None:
        """Put an emoji reaction on one of your messages."""

    @abstractmethod
    def mark_read(self, message_id: str) -> None:
        """Show that one of your messages was seen: blue ticks on WhatsApp, "typing…" on Telegram."""
