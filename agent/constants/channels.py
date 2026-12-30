"""The chat apps the agent works with."""

from agent.constants.base import ConstantNamespace


class ChannelName(ConstantNamespace):
    """Names under which chat apps register themselves (the CHANNELS setting picks one or more)."""

    WHATSAPP = "whatsapp"
    TELEGRAM = "telegram"


class ChannelIdPrefix(ConstantNamespace):
    """What every sender, message and voice-note id of a chat app starts with.

    WhatsApp's is empty, so memory and Undo buttons saved before other chat apps existed keep working.
    """

    WHATSAPP = ""
    TELEGRAM = "tg."
