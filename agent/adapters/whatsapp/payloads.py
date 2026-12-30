"""JSON bodies for the WhatsApp Cloud API /messages endpoint."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from agent.constants.limits import Limit
from agent.constants.replies import ButtonLabel, ReplyText
from agent.constants.whatsapp import WhatsAppField, WhatsAppMessageType, WhatsAppValue
from agent.domain.models import ReplyButton


class GraphMessageBuilder:
    """Writes the exact JSON WhatsApp expects for a text reply, tappable answers, a reaction and a read receipt."""

    def text(self, to: str, body: str) -> dict[str, Any]:
        """A plain text reply."""
        return {
            **self._envelope(to, WhatsAppMessageType.TEXT),
            WhatsAppField.TEXT: {WhatsAppField.PREVIEW_URL: False, WhatsAppField.BODY: self.fit(body)},
        }

    def buttons(self, to: str, body: str, buttons: Sequence[ReplyButton]) -> dict[str, Any]:
        """A reply with tappable answers; tapping one sends its id back to the webhook.

        Up to 3 answers of up to 20 characters become reply buttons. More, or longer ones,
        become a list behind a "Choose" button (up to 10 rows; a long answer is cut in the
        row title and shown whole, up to 72 characters, under it).
        """
        fits_buttons = len(buttons) <= Limit.MAX_REPLY_BUTTONS and all(
            len(button.title) <= Limit.BUTTON_TITLE_CHARS for button in buttons
        )
        action = self._button_action(buttons) if fits_buttons else self._list_action(buttons)
        kind = WhatsAppValue.INTERACTIVE_BUTTON if fits_buttons else WhatsAppValue.INTERACTIVE_LIST
        return {
            **self._envelope(to, WhatsAppMessageType.INTERACTIVE),
            WhatsAppField.INTERACTIVE: {
                WhatsAppField.TYPE: kind,
                WhatsAppField.BODY: {WhatsAppField.TEXT: self.fit(body)},
                WhatsAppField.ACTION: action,
            },
        }

    def reaction(self, to: str, message_id: str, emoji: str) -> dict[str, Any]:
        """An emoji reaction on one of your messages."""
        return {
            **self._envelope(to, WhatsAppMessageType.REACTION),
            WhatsAppField.REACTION: {WhatsAppField.MESSAGE_ID: message_id, WhatsAppField.EMOJI: emoji},
        }

    def read_receipt(self, message_id: str) -> dict[str, Any]:
        """Marks one of your messages as read (blue ticks)."""
        return {
            WhatsAppField.MESSAGING_PRODUCT: WhatsAppValue.PRODUCT,
            WhatsAppField.STATUS: WhatsAppValue.STATUS_READ,
            WhatsAppField.MESSAGE_ID: message_id,
        }

    def fit(self, body: str, limit: int = Limit.MAX_REPLY_CHARS) -> str:
        """Cut text to `limit` characters, ending with "…" when it was longer."""
        if len(body) <= limit:
            return body
        return body[: limit - len(ReplyText.ELLIPSIS)] + ReplyText.ELLIPSIS

    def _button_action(self, buttons: Sequence[ReplyButton]) -> dict[str, Any]:
        return {
            WhatsAppField.BUTTONS: [
                {
                    WhatsAppField.TYPE: WhatsAppValue.BUTTON_TYPE_REPLY,
                    WhatsAppField.REPLY: {WhatsAppField.ID: button.button_id, WhatsAppField.TITLE: button.title},
                }
                for button in buttons
            ]
        }

    def _list_action(self, buttons: Sequence[ReplyButton]) -> dict[str, Any]:
        rows: list[dict[str, str]] = []
        for button in buttons[: Limit.MAX_LIST_ROWS]:
            row = {
                WhatsAppField.ID: button.button_id,
                WhatsAppField.TITLE: self.fit(button.title, Limit.ROW_TITLE_CHARS),
            }
            if len(button.title) > Limit.ROW_TITLE_CHARS:
                row[WhatsAppField.DESCRIPTION] = self.fit(button.title, Limit.ROW_DESCRIPTION_CHARS)
            rows.append(row)
        return {WhatsAppField.BUTTON: ButtonLabel.CHOOSE, WhatsAppField.SECTIONS: [{WhatsAppField.ROWS: rows}]}

    def _envelope(self, to: str, message_type: str) -> dict[str, Any]:
        return {
            WhatsAppField.MESSAGING_PRODUCT: WhatsAppValue.PRODUCT,
            WhatsAppField.RECIPIENT_TYPE: WhatsAppValue.RECIPIENT_INDIVIDUAL,
            WhatsAppField.TO: to,
            WhatsAppField.TYPE: message_type,
        }
