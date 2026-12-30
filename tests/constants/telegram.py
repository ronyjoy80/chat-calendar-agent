"""Values for the Telegram tests: a made-up bot, users and files."""

from agent.constants.base import ConstantNamespace


class TelegramSample(ConstantNamespace):
    """A fake bot token and secret, fake users, and what is inside the Telegram fixtures."""

    BOT_TOKEN = "100000001:test-token_ABC"
    TOKEN_SECRET_PART = "test-token_ABC"
    BAD_TOKENS = ("100000001:has a space", "no-colon", "@my_calendar_bot", "100000001:line\nbreak")
    WEBHOOK_SECRET = "test-webhook-secret"
    WRONG_SECRET = "téléphone"
    BOT_NAME = "test_calendar_bot"
    USER_ID = 700000001
    STRANGER_ID = 700000099
    USER_LIST = " 700000001, 700000099 ,"
    USER_NAME_LIST = "@test_user"
    SENDER = "tg.700000001"
    MESSAGE_ID = "tg.700000001.11"
    FORWARDED_ID = "tg.700000001.14"
    TAP_ID = "tg.700000001.21.3006477107286458001"
    CALLBACK_ID = "3006477107286458001"
    TAPPED_MESSAGE = 21
    MESSAGE_NUMBER = 11
    YES_BUTTON = "yes:tg.700000001.11"
    FILE_ID = "AwACAgUAAxkBAAMN-test_voice"
    MEDIA_ID = "tg.AwACAgUAAxkBAAMN-test_voice"
    FILE_PATH = "voice/file_1.oga"
    MUSIC_PATH = "music/my song.MP3"
    MUSIC_MIME = "audio/mpeg"
    NO_SUFFIX_PATH = "voice/file_1"
    FILE_URL = "https://api.telegram.org/file/bot100000001:test-token_ABC/voice/file_1.oga"
    FILE_URL_QUOTED = "https://api.telegram.org/file/bot100000001:test-token_ABC/music/my%20song.MP3"
    METHOD_URL = "https://api.telegram.org/bot100000001:test-token_ABC/sendMessage"
    BROKEN_IDS = ("tg.", "tg.700000001", "tg.700000001.x", "tg.x.11")
    LONGEST_BUTTON_BYTES = 64
    LARGEST_USER_ID = 2**52 - 1
    LARGEST_MESSAGE_NUMBER = 2**31 - 1
    LONGEST_CALLBACK_ID = "-9223372036854775808"
    OK_JSON = b'{"ok": true, "result": {"message_id": 22}}'
    REFUSED_JSON = b'{"ok": false, "error_code": 400, "description": "Bad Request: chat not found"}'
    REFUSED_TEXT = "chat not found"
    NOT_AN_UPDATE = (b"[]", b'{"update_id": 1}', b'{"update_id": 1, "message": "text"}', b'{"update_id": 1, "edited_message": {}}')
    HELP = "/help"
    STARTLED = "/started the project, finish by Friday"
    WEBHOOK_URL = "https://tg-webhook.example.test"
    OTHER_CODE = "/start someone-elses-code"
    LINK_CODE = r"start=([0-9a-f]+)"
    FIRST_NAME = "Test"


class TelegramFixtureField(ConstantNamespace):
    """Fields of a sample update the tests change."""

    TEXT = "text"
