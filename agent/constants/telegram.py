"""Telegram Bot API vocabulary: update fields, methods, addresses, ids and reactions."""

from types import MappingProxyType

from agent.constants.base import ConstantNamespace
from agent.constants.replies import Emoji


class TelegramField(ConstantNamespace):
    """JSON field names in Telegram's updates and in the calls the agent makes."""

    # Every answer.
    OK = "ok"
    RESULT = "result"
    ERROR_TEXT = "description"
    # An update.
    UPDATE_ID = "update_id"
    MESSAGE = "message"
    CALLBACK_QUERY = "callback_query"
    ID = "id"
    FROM = "from"
    CHAT = "chat"
    TYPE = "type"
    MESSAGE_ID = "message_id"
    DATE = "date"
    TEXT = "text"
    VOICE = "voice"
    AUDIO = "audio"
    MIME_TYPE = "mime_type"
    FORWARD_ORIGIN = "forward_origin"
    DATA = "data"
    # A file.
    FILE_ID = "file_id"
    FILE_PATH = "file_path"
    FILE_SIZE = "file_size"
    # Calls.
    CHAT_ID = "chat_id"
    LINK_PREVIEW_OPTIONS = "link_preview_options"
    IS_DISABLED = "is_disabled"
    REPLY_MARKUP = "reply_markup"
    INLINE_KEYBOARD = "inline_keyboard"
    CALLBACK_DATA = "callback_data"
    CALLBACK_QUERY_ID = "callback_query_id"
    REACTION = "reaction"
    EMOJI = "emoji"
    ACTION = "action"
    # Setting the bot up.
    USERNAME = "username"
    FIRST_NAME = "first_name"
    URL = "url"
    SECRET_TOKEN = "secret_token"
    ALLOWED_UPDATES = "allowed_updates"
    OFFSET = "offset"
    TIMEOUT = "timeout"


class TelegramValue(ConstantNamespace):
    """Fixed values that appear in Telegram updates and calls."""

    PRIVATE_CHAT = "private"
    REACTION_EMOJI = "emoji"
    TYPING = "typing"
    # The only updates the agent asks for: new messages and button taps.
    UPDATE_KINDS = ("message", "callback_query")


class TelegramCommand(ConstantNamespace):
    """Commands every Telegram bot is expected to answer; Start is the button a new chat opens with."""

    WELCOME = frozenset({"/start", "/help"})


class TelegramMethod(ConstantNamespace):
    """Bot API methods the agent calls."""

    SEND_MESSAGE = "sendMessage"
    SET_REACTION = "setMessageReaction"
    SEND_CHAT_ACTION = "sendChatAction"
    ANSWER_CALLBACK = "answerCallbackQuery"
    EDIT_BUTTONS = "editMessageReplyMarkup"
    GET_FILE = "getFile"
    GET_ME = "getMe"
    GET_UPDATES = "getUpdates"
    SET_WEBHOOK = "setWebhook"


class TelegramApi(ConstantNamespace):
    """Bot API addresses; they hold the bot token, so they must never be logged."""

    METHOD_URL = "https://api.telegram.org/bot{token}/{method}"
    FILE_URL = "https://api.telegram.org/file/bot{token}/{path}"


class TelegramFormat(ConstantNamespace):
    """Shape of the bot token and of the ids the agent makes for Telegram senders and messages."""

    TOKEN_PATTERN = r"\d+:[A-Za-z0-9_-]+"
    ID_SEPARATOR = "."
    MESSAGE_ID = "{chat}.{message}"
    TAP_ID = "{chat}.{message}.{callback}"


class TelegramReaction(ConstantNamespace):
    """Telegram allows only some emojis as reactions; these stand in for the ones it refuses."""

    STAND_INS = MappingProxyType({Emoji.DONE: "\U0001f44d", Emoji.FAILED: "\U0001f622"})
