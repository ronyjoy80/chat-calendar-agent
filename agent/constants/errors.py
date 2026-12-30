"""Error messages raised by the agent; templates are filled with str.format."""

from agent.constants.base import ConstantNamespace


class ErrorMessage(ConstantNamespace):
    """Messages carried by the agent's exceptions."""

    MISSING_SETTING = "Missing required setting {}"
    INVALID_TIME_ZONE = "Unknown time zone {!r}"
    REGISTRY_UNKNOWN_KEY = "Nothing is registered under {!r} in {}; choose one of: {}"
    REGISTRY_DUPLICATE_KEY = "{!r} is already registered in {}"
    REGISTRY_WRONG_TYPE = "{} cannot join {}: it is not a {}"
    SIGNATURE_MISSING = "{} header is missing"
    SIGNATURE_MISMATCH = "{} header is wrong"
    NO_SUBSCRIPTION_CHECK = "This chat app does not check the webhook with a GET"
    VERIFY_TOKEN_MISMATCH = "Subscription check failed: wrong mode or verify token"
    PAYLOAD_NOT_JSON = "Webhook body is not JSON"
    SERVICE_HTTP_ERROR = "{} answered {}: {}"
    SERVICE_UNREACHABLE = "{} is unreachable: {}"
    SERVICE_BAD_JSON = "{} sent a body that is not a JSON object"
    TELEGRAM_REFUSED = "Telegram refused {}: {}"
    TELEGRAM_ID_INVALID = "A Telegram chat or message id is not a number"
    TELEGRAM_TOKEN_INVALID = "TELEGRAM_BOT_TOKEN does not look like a token from @BotFather (digits, a colon, then letters)"
    TELEGRAM_USERS_INVALID = "TELEGRAM_ALLOWED_USERS must hold numeric Telegram user ids, not @names"
    CHANNEL_NOT_SET_UP = "This message came from a chat app that is not in the CHANNELS setting"
    RESPONSE_TOO_LARGE = "Download is larger than {} bytes"
    MEDIA_URL_INVALID = "Media URL is missing or not HTTPS"
    MEDIA_ID_MISSING = "Voice note has no media id"
    TEXT_MISSING = "Text message has no text"
    AUDIO_TOO_LONG = "Voice note is larger than {} bytes"
    GEMINI_ERROR = "Gemini answered {}: {}"
    EXTRACTION_EMPTY = "Gemini gave no answer"
    EXTRACTION_INVALID = "Gemini's answer is not the expected JSON: {}"
    CALENDAR_ERROR = "Google Calendar answered {}: {}"
    CALENDAR_AUTH = "Google Calendar sign-in failed; run tools/calendar_authorizer.py again: {}"
    CALENDAR_UNREACHABLE = "Google Calendar is unreachable: {}"
    CREDENTIALS_INVALID = (
        "GOOGLE_CALENDAR_CREDENTIALS must be JSON with client_id, client_secret and refresh_token"
    )
    GOOGLE_CLOUD_ERROR = "Google Cloud call failed: {}"
    TASK_PAYLOAD_INVALID = "Cloud Task body is not a valid message: {}"
    EVENT_GONE = "Event {} is no longer in the calendar"
