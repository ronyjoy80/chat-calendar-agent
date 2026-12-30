"""Shortening of texts that are longer than a chat app allows."""

from __future__ import annotations

from agent.constants.replies import ReplyText


class TextLimit:
    """Cuts a reply or button label to the chat app's limit, ending with "…" so you can see something is missing."""

    @staticmethod
    def fit(text: str, limit: int) -> str:
        """Return `text`, cut to `limit` characters when it is longer."""
        if len(text) <= limit:
            return text
        return text[: limit - len(ReplyText.ELLIPSIS)] + ReplyText.ELLIPSIS
