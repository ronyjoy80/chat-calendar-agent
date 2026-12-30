"""Made-up values the tests use: fake phone numbers, fake secrets, sample messages and times (nothing real)."""

from agent.constants.base import ConstantNamespace


class SampleValue(ConstantNamespace):
    """Fake identities, secrets and settings."""

    SENDER = "919800000001"
    SENDER_FORMATTED = "+91 98000 00001"
    OTHER_SENDER = "919800000002"
    STRANGER = "919800000099"
    SENDER_LIST = "+91 98000 00001, 919800000002, , "
    BLANK = "   "
    BOTH_CHANNELS = " Telegram, whatsapp ,"
    UNKNOWN_CHANNEL = "carrier-pigeon"
    MESSAGE_ID = "wamid.TEST000001"
    OTHER_MESSAGE_ID = "wamid.TEST000002"
    TAP_MESSAGE_ID = "wamid.TEST000003"
    APP_SECRET = "test-app-secret"
    VERIFY_TOKEN = "test-verify-token"
    ACCESS_TOKEN = "test-access-token"
    PHONE_NUMBER_ID = "100000000000001"
    GRAPH_VERSION = "v99.0"
    GEMINI_KEY = "test-gemini-key"
    GEMINI_MODEL = "gemini-test-model"
    PROJECT = "test-project"
    WORKER_URL = "https://worker.example.test/process"
    SERVICE_ACCOUNT = "tasks@test-project.iam.gserviceaccount.com"
    CREDENTIALS_JSON = '{"client_id": "id-1", "client_secret": "secret-1", "refresh_token": "token-1"}'
    BAD_TIME_ZONE = "Mars/Olympus_Mons"
    LOG_LEVEL = "debug"
    MEDIA_ID = "media-0001"
    MIME_OGG = "audio/ogg"
    MIME_OGG_WITH_CODEC = "audio/ogg; codecs=opus"
    AUDIO_BYTES = b"OggS-fake-voice-note"
    EVENT_ID = "event-0001"
    OTHER_EVENT_ID = "event-0002"
    BUSY_EVENT_ID = "busy-0001"
    LABEL = "E1"
    OTHER_LABEL = "E2"
    UNKNOWN_LABEL = "E9"


class SampleText(ConstantNamespace):
    """Sample message text and action item fields."""

    MESSAGE = "Dentist on Friday at 4pm"
    TITLE = "Dentist"
    PADDED_TITLE = "   Dentist   "
    LOCATION = "Clinic, MG Road"
    NOTES = "Bring the old x-ray"
    TRANSCRIPT = "Pay the electricity bill on Saturday"
    UNKNOWN_CATEGORY = "astronomy"
    LONG_CHARACTER = "a"
    NOT_JSON = b"{not json"
    JSON_LIST = b"[]"
    INVALID_UTF8 = b"\xff\xfe{}"
    NEW_TITLE = "Dentist check-up"
    BUSY_TITLE = "Team call"
    QUESTION = "Which meeting should I make red?"
    OPTION = "Dentist, Sat 5 Dec"
    OTHER_OPTION = "Team call, Sat 5 Dec"
    LONG_OPTION = "Quarterly planning meeting with the whole team, Sat 5 Dec"
    TYPED_YES = "yes"


class SampleField(ConstantNamespace):
    """InboundMessage field names, for building sample messages with changes."""

    KIND = "kind"
    TEXT = "text"
    MEDIA_ID = "media_id"
    MEDIA_MIME = "media_mime"


class SampleTime(ConstantNamespace):
    """Fixed moments: "now" is Friday 4 Dec 2026, 10:00 in Asia/Kolkata."""

    NOW = (2026, 12, 4, 10, 0)
    START_LOCAL_ISO = "2026-12-05T16:00:00"
    END_LOCAL_ISO = "2026-12-05T17:00:00"
    END_BEFORE_START_ISO = "2026-12-05T15:00:00"
    START_UTC_ISO = "2026-12-05T10:30:00+00:00"
    START_LOCAL = (2026, 12, 5, 16, 0)
    END_LOCAL = (2026, 12, 5, 17, 0)
    BUSY_START_LOCAL = (2026, 12, 5, 16, 30)
    BUSY_END_LOCAL = (2026, 12, 5, 17, 30)
    MOVED_START_LOCAL = (2026, 12, 6, 9, 0)
    MOVED_END_LOCAL = (2026, 12, 6, 10, 0)
    MOVED_START_ISO = "2026-12-06T09:00:00"
    SAME_TIME_NEXT_DAY_START = (2026, 12, 6, 16, 0)
    SAME_TIME_NEXT_DAY_END = (2026, 12, 6, 17, 0)
    LATER_ADDED = (2026, 12, 4, 11, 0)
    LONG_AGO = (2026, 10, 1, 10, 0)
    DAY_ISO = "2026-12-06"
    DAY = (2026, 12, 6)
    SATURDAY = (2026, 12, 5)
    TODAY = (2026, 12, 4)
    NOT_A_TIME = "next friday"
