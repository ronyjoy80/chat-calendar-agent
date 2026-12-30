"""Which WhatsApp message is being handled right now, so every log line can carry its id."""

from __future__ import annotations

from contextvars import ContextVar, Token
from types import TracebackType
from typing import ClassVar

from agent.constants.app import ContextName


class MessageContext:
    """Holds the id of the message the current request is working on (one value per request context)."""

    _current: ClassVar[ContextVar[str | None]] = ContextVar(ContextName.MESSAGE_ID, default=None)

    @classmethod
    def current_id(cls) -> str | None:
        """Return the id of the message being handled, or None outside a message."""
        return cls._current.get()

    @classmethod
    def scope(cls, message_id: str) -> MessageScope:
        """Return a context manager that marks `message_id` as current while it is open."""
        return MessageScope(cls._current, message_id)


class MessageScope:
    """Sets the current message id on entry and restores the previous value on exit."""

    def __init__(self, variable: ContextVar[str | None], message_id: str) -> None:
        self._variable = variable
        self._message_id = message_id
        self._token: Token[str | None] | None = None

    def __enter__(self) -> str:
        self._token = self._variable.set(self._message_id)
        return self._message_id

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._token is not None:
            self._variable.reset(self._token)
            self._token = None
