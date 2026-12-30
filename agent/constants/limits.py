"""Meaningful numbers: size caps, timeouts, retry counts and scheduling defaults."""

from agent.constants.base import ConstantNamespace


class Limit(ConstantNamespace):
    """Caps and defaults; changing one here changes it everywhere."""

    # Network calls.
    HTTP_TIMEOUT_SECONDS = 15.0
    GEMINI_TIMEOUT_MS = 60_000
    GEMINI_TEMPERATURE = 0.0
    RETRY_ATTEMPTS = 3
    RETRY_BASE_DELAY_SECONDS = 0.5
    RETRY_MAX_DELAY_SECONDS = 4.0
    MILLISECONDS_PER_SECOND = 1000

    # Sizes. Voice notes are Opus at roughly 16-32 kbit/s, so 1 MB is about 5 minutes.
    MAX_AUDIO_BYTES = 1_000_000
    MAX_JSON_BYTES = 1_000_000
    MAX_TEXT_CHARS = 4_000
    MAX_TITLE_CHARS = 120
    MAX_NOTES_CHARS = 2_000
    MAX_ITEMS_PER_MESSAGE = 10
    MAX_REPLY_CHARS = 1_000
    ERROR_BODY_CHARS = 300

    # Scheduling.
    DEFAULT_EVENT_MINUTES = 30
    ALL_DAY_SPAN_DAYS = 1
    MIN_CONFIDENCE = 0.5
    CONFIDENCE_FLOOR = 0.0
    CONFIDENCE_CEILING = 1.0

    # Ledger and queue. TASK_MAX_ATTEMPTS must match --max-attempts in deploy/deploy.ps1.
    LEDGER_TTL_DAYS = 30
    TASK_MAX_ATTEMPTS = 5

    # Memory: the events the agent added or changed for you, newest first, kept 30 days.
    MEMORY_ENTRIES = 20
    MEMORY_DAYS = 30
    MAX_LABEL_CHARS = 8
    # Scratchpad: how long a change or question waits for your answer (also WhatsApp's reply window).
    PENDING_HOURS = 24
    MAX_QUESTION_CHARS = 300
    MAX_OPTIONS = 10
    MAX_OPTION_CHARS = 72
    # Clash check: how many calendar events to read per time range, and how many to list.
    CLASH_LOOKUP = 10
    MAX_CLASHES = 3

    # Tappable answers: WhatsApp's limits; Telegram uses the first two to choose its layout.
    MAX_REPLY_BUTTONS = 3
    BUTTON_TITLE_CHARS = 20
    MAX_LIST_ROWS = 10
    ROW_TITLE_CHARS = 24
    ROW_DESCRIPTION_CHARS = 72

    # Telegram allows 4,096 characters and counts most emojis as two.
    TELEGRAM_REPLY_CHARS = 4_000
