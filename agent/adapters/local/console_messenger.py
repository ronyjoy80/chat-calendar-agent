"""Messenger that prints the agent's replies in the terminal instead of sending them on WhatsApp."""

from __future__ import annotations

import itertools
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from agent.constants.errors import ErrorMessage
from agent.constants.limits import Limit
from agent.constants.local_chat import LocalChatText, LocalChatValue
from agent.core.errors import AudioTooLongError, PermanentIntegrationError
from agent.domain.models import AudioClip, ReplyButton
from agent.ports.messenger import Messenger


class ConsoleMessenger(Messenger):
    """Prints replies and reactions; the answers under the latest reply are numbered and stand in for WhatsApp's buttons.

    Voice notes are files on this computer, registered with add_media and read like a
    download, with the same 1 MB cap as WhatsApp's.
    """

    def __init__(self, output: TextIO | None = None) -> None:
        self._output = output or sys.stdout
        self._media: dict[str, tuple[Path, str]] = {}
        self._media_numbers = itertools.count(1)
        self._buttons: tuple[ReplyButton, ...] = ()

    def add_media(self, path: Path, mime_type: str) -> str:
        """Register a voice note file and return the media id a message carries for it."""
        media_id = LocalChatValue.MEDIA_ID.format(next(self._media_numbers))
        self._media[media_id] = (path, mime_type)
        return media_id

    def tap(self, choice: str) -> str | None:
        """The id of the answer numbered `choice` under the latest reply, or None when `choice` is not one of them."""
        if not choice.isdigit():
            return None
        number = int(choice)
        if 1 <= number <= len(self._buttons):
            return self._buttons[number - 1].button_id
        return None

    def download_media(self, media_id: str) -> AudioClip:
        entry = self._media.get(media_id)
        if entry is None:
            raise PermanentIntegrationError(LocalChatText.UNKNOWN_MEDIA.format(media_id))
        path, mime_type = entry
        if path.stat().st_size > Limit.MAX_AUDIO_BYTES:
            raise AudioTooLongError(ErrorMessage.AUDIO_TOO_LONG.format(Limit.MAX_AUDIO_BYTES))
        return AudioClip(data=path.read_bytes(), mime_type=mime_type)

    def send_text(self, to: str, body: str) -> None:
        # A plain reply has no answers, so numbers typed next are text again.
        self._buttons = ()
        self._print(LocalChatText.REPLY.format(body))

    def send_buttons(self, to: str, body: str, buttons: Sequence[ReplyButton]) -> None:
        self._buttons = tuple(buttons)
        self._print(LocalChatText.REPLY.format(body))
        for number, button in enumerate(self._buttons, start=1):
            self._print(LocalChatText.BUTTON.format(number, button.title))

    def react(self, to: str, message_id: str, emoji: str) -> None:
        self._print(LocalChatText.REACTION.format(emoji))

    def mark_read(self, message_id: str) -> None:
        """Nothing to show: the terminal has no blue ticks."""

    def _print(self, text: str) -> None:
        print(text, file=self._output, flush=True)
