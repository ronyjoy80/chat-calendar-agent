"""Names of settings, packages and plain-text separators the agent relies on."""

from agent.constants.base import ConstantNamespace


class EnvVar(ConstantNamespace):
    """Environment variable names; Cloud Run maps the Secret Manager secrets onto some of them."""

    CHANNELS = "CHANNELS"
    WA_APP_SECRET = "WA_APP_SECRET"
    WA_VERIFY_TOKEN = "WA_VERIFY_TOKEN"
    WA_ACCESS_TOKEN = "WA_ACCESS_TOKEN"
    WA_PHONE_NUMBER_ID = "WA_PHONE_NUMBER_ID"
    WA_GRAPH_VERSION = "WA_GRAPH_VERSION"
    ALLOWED_SENDERS = "ALLOWED_SENDERS"
    TELEGRAM_BOT_TOKEN = "TELEGRAM_BOT_TOKEN"
    TELEGRAM_WEBHOOK_SECRET = "TELEGRAM_WEBHOOK_SECRET"
    TELEGRAM_ALLOWED_USERS = "TELEGRAM_ALLOWED_USERS"
    GEMINI_API_KEY = "GEMINI_API_KEY"
    GEMINI_MODEL = "GEMINI_MODEL"
    EXTRACTOR = "EXTRACTOR"
    GOOGLE_CALENDAR_CREDENTIALS = "GOOGLE_CALENDAR_CREDENTIALS"
    CALENDAR_ID = "CALENDAR_ID"
    TIME_ZONE = "TIME_ZONE"
    GCP_PROJECT = "GCP_PROJECT"
    TASKS_LOCATION = "TASKS_LOCATION"
    TASKS_QUEUE = "TASKS_QUEUE"
    WORKER_URL = "WORKER_URL"
    TASKS_SERVICE_ACCOUNT = "TASKS_SERVICE_ACCOUNT"
    LOG_LEVEL = "LOG_LEVEL"


class Defaults(ConstantNamespace):
    """Values used when an optional setting is not given."""

    # A deployment made before the CHANNELS setting existed is a WhatsApp one.
    CHANNELS = "whatsapp"
    GRAPH_VERSION = "v23.0"
    # gemini-2.5-flash-lite is closed to new users since late 2026 (404 from the API).
    GEMINI_MODEL = "gemini-3.5-flash-lite"
    EXTRACTOR = "gemini"
    CALENDAR_ID = "primary"
    TIME_ZONE = "Asia/Kolkata"
    TASKS_LOCATION = "us-central1"
    TASKS_QUEUE = "whatsapp-messages"
    LOG_LEVEL = "INFO"


class ExtractorName(ConstantNamespace):
    """Names under which understanding engines register themselves (the EXTRACTOR setting picks one)."""

    GEMINI = "gemini"


class Separator(ConstantNamespace):
    """Characters used to split or join plain-text values."""

    LIST = ","
    LIST_JOIN = ", "
    NEW_LINE = "\n"
    BLANK_LINE = "\n\n"
    EMPTY = ""
    MIME_PARAMS = ";"


class Encoding(ConstantNamespace):
    """Text encodings used when turning text into bytes and back."""

    UTF8 = "utf-8"
    ASCII = "ascii"
    ERRORS_REPLACE = "replace"


class ModuleName(ConstantNamespace):
    """Python module names the code compares against."""

    MAIN = "__main__"


class PackageName(ConstantNamespace):
    """Python packages the agent loads files from."""

    PROMPTS = "agent.prompts"


class ContextName(ConstantNamespace):
    """Names of context variables that follow one message through the code."""

    MESSAGE_ID = "message_id"
