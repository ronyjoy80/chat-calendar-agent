"""Parameters of the Bot API calls the agent makes."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from agent.adapters.telegram.ids import TelegramMessageRef
from agent.constants.limits import Limit
from agent.constants.telegram import TelegramField, TelegramReaction, TelegramValue
from agent.domain.models import ReplyButton
from agent.domain.text_limit import TextLimit


class TelegramMessageBuilder:
    """Writes what Telegram expects for a reply, tappable answers, a reaction, "typing…" and an answered tap.

    Replies are sent as plain text, so a title with symbols such as * or < is shown as it is.
    """

    def text(self, chat_id: int, body: str) -> dict[str, Any]:
        """A plain text reply, without a preview of the links in it."""
        return {
            TelegramField.CHAT_ID: chat_id,
            TelegramField.TEXT: TextLimit.fit(body, Limit.TELEGRAM_REPLY_CHARS),
            TelegramField.LINK_PREVIEW_OPTIONS: {TelegramField.IS_DISABLED: True},
        }

    def buttons(self, chat_id: int, body: str, buttons: Sequence[ReplyButton]) -> dict[str, Any]:
        """A reply with tappable answers: a few short ones side by side, otherwise one per line."""
        keys = [
            {TelegramField.TEXT: button.title, TelegramField.CALLBACK_DATA: button.button_id} for button in buttons
        ]
        side_by_side = len(buttons) <= Limit.MAX_REPLY_BUTTONS and all(
            len(button.title) <= Limit.BUTTON_TITLE_CHARS for button in buttons
        )
        rows = [keys] if side_by_side else [[key] for key in keys]
        return {**self.text(chat_id, body), TelegramField.REPLY_MARKUP: {TelegramField.INLINE_KEYBOARD: rows}}

    def reaction(self, ref: TelegramMessageRef, emoji: str) -> dict[str, Any]:
        """An emoji reaction on a message, with a stand-in for an emoji Telegram does not allow."""
        allowed = TelegramReaction.STAND_INS.get(emoji, emoji)
        reaction = {TelegramField.TYPE: TelegramValue.REACTION_EMOJI, TelegramField.EMOJI: allowed}
        return {**self._place(ref), TelegramField.REACTION: [reaction]}

    def typing(self, chat_id: int) -> dict[str, Any]:
        """The "typing…" line at the top of the chat; Telegram takes it away after about 5 seconds."""
        return {TelegramField.CHAT_ID: chat_id, TelegramField.ACTION: TelegramValue.TYPING}

    def answered(self, callback_id: str) -> dict[str, Any]:
        """Ends the waiting animation on a tapped button."""
        return {TelegramField.CALLBACK_QUERY_ID: callback_id}

    def without_buttons(self, ref: TelegramMessageRef) -> dict[str, Any]:
        """Takes the buttons off a message, so an answer cannot be tapped twice."""
        return {**self._place(ref), TelegramField.REPLY_MARKUP: {TelegramField.INLINE_KEYBOARD: []}}

    def file(self, file_id: str) -> dict[str, Any]:
        """Asks where a voice note can be downloaded."""
        return {TelegramField.FILE_ID: file_id}

    def _place(self, ref: TelegramMessageRef) -> dict[str, Any]:
        return {TelegramField.CHAT_ID: ref.chat_id, TelegramField.MESSAGE_ID: ref.message_id}
