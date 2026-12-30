"""The ids the agent gives Telegram's senders, messages, taps and voice notes."""

from __future__ import annotations

from dataclasses import dataclass

from agent.constants.channels import ChannelIdPrefix
from agent.constants.errors import ErrorMessage
from agent.constants.telegram import TelegramFormat
from agent.core.errors import PermanentIntegrationError


@dataclass(frozen=True, slots=True)
class TelegramMessageRef:
    """Where a message is in Telegram, and which tap it was when it is one."""

    chat_id: int
    message_id: int
    callback_id: str | None = None


class TelegramId:
    """Turns Telegram's numbers into ids that are unique across chats and chat apps, and back.

    - sender: "tg.<user>"; in a private chat the chat has the same number
    - message: "tg.<chat>.<message>", because message numbers start again in every chat
    - tap: "tg.<chat>.<message>.<tap>", because one message can be tapped more than once
    - voice note: "tg.<file>"
    """

    @staticmethod
    def of(value: int | str) -> str:
        """The id of a sender or a voice note."""
        return ChannelIdPrefix.TELEGRAM + str(value)

    @classmethod
    def of_message(cls, ref: TelegramMessageRef) -> str:
        """The id of a message, or of a tap on one."""
        template = TelegramFormat.MESSAGE_ID if ref.callback_id is None else TelegramFormat.TAP_ID
        return cls.of(template.format(chat=ref.chat_id, message=ref.message_id, callback=ref.callback_id))

    @staticmethod
    def value(identifier: str) -> str:
        """What Telegram calls the sender or voice note behind `identifier`."""
        return identifier.removeprefix(ChannelIdPrefix.TELEGRAM)

    @classmethod
    def chat(cls, sender: str) -> int:
        """The private chat to answer `sender` in."""
        return cls._number(cls.value(sender))

    @classmethod
    def message(cls, identifier: str) -> TelegramMessageRef:
        """Where the message (or tap) behind `identifier` is."""
        chat, _, rest = cls.value(identifier).partition(TelegramFormat.ID_SEPARATOR)
        message, _, callback = rest.partition(TelegramFormat.ID_SEPARATOR)
        return TelegramMessageRef(cls._number(chat), cls._number(message), callback or None)

    @staticmethod
    def _number(text: str) -> int:
        try:
            return int(text)
        except ValueError as error:
            raise PermanentIntegrationError(ErrorMessage.TELEGRAM_ID_INVALID) from error
