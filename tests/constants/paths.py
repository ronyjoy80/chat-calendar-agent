"""Folder and file names the tests read from disk."""

from agent.constants.base import ConstantNamespace


class SuitePath(ConstantNamespace):
    """Folders under the project root that the tests use."""

    TESTS = "tests"
    FIXTURES = "fixtures"
    JSON_SUFFIX = ".json"


class FixtureName(ConstantNamespace):
    """Webhook payloads the chat apps send, saved as JSON under tests/fixtures (fake numbers only)."""

    # Deliveries from Meta.

    TEXT = "text_message"
    VOICE = "voice_note"
    STATUS = "status_update"
    UNDO = "undo_button"
    IMAGE = "image_message"
    FORWARDED = "forwarded_text"
    STRANGER = "stranger_text"
    TWO_MESSAGES = "two_messages"
    YES = "yes_button"
    PICK = "list_pick"
    FAILED = "failed_status"

    # Updates Telegram sends.
    TELEGRAM_TEXT = "telegram_text"
    TELEGRAM_START = "telegram_start"
    TELEGRAM_VOICE = "telegram_voice"
    TELEGRAM_FORWARDED = "telegram_forwarded"
    TELEGRAM_PHOTO = "telegram_photo"
    TELEGRAM_YES_TAP = "telegram_yes_tap"
    TELEGRAM_STRANGER = "telegram_stranger"
    TELEGRAM_GROUP = "telegram_group"


class FixtureValue(ConstantNamespace):
    """Values inside the JSON fixtures that the tests check for."""

    TIMESTAMP = 1796358600
    VOICE_ID = "wamid.TEST000003"
    UNDO_ID = "wamid.TEST000004"
    IMAGE_ID = "wamid.TEST000005"
    FORWARDED_ID = "wamid.TEST000006"
    STRANGER_ID = "wamid.TEST000007"
    UNDO_BUTTON = "undo:wamid.TEST000001"
    YES_BUTTON = "yes:wamid.TEST000001"
    PICK_ROW = "pick:wamid.TEST000001:1"
    FAILED_CODE = "131009"
    FAILED_TITLE = "Parameter value is not valid"
    FAILED_DETAILS = "Button title length invalid"
    MIME_WITH_CODEC = "audio/ogg; codecs=opus"
