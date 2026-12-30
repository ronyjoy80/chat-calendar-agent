"""Settings, split into groups so each Cloud Run function needs (and is given) only its own secrets."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from agent.constants.app import Defaults, EnvVar, Separator
from agent.constants.errors import ErrorMessage
from agent.constants.telegram import TelegramFormat
from agent.core.errors import ConfigurationError
from agent.domain.phone import PhoneNumber


@dataclass(frozen=True, slots=True)
class WhatsAppWebhookSettings:
    """What the WhatsApp webhook needs to trust Meta's calls and know whose messages to accept."""

    app_secret: str
    verify_token: str
    allowed_senders: frozenset[str]


@dataclass(frozen=True, slots=True)
class WhatsAppApiSettings:
    """What the worker needs to call the WhatsApp Cloud API as the bot's number."""

    access_token: str
    phone_number_id: str
    graph_version: str


@dataclass(frozen=True, slots=True)
class TelegramWebhookSettings:
    """What the Telegram webhook needs to trust Telegram's calls and know whose messages to accept."""

    secret_token: str
    allowed_users: frozenset[int]


@dataclass(frozen=True, slots=True)
class TelegramApiSettings:
    """What the worker needs to act as your Telegram bot."""

    bot_token: str


@dataclass(frozen=True, slots=True)
class GeminiSettings:
    """Which understanding engine and model to use, and its key."""

    api_key: str
    model: str
    extractor: str


@dataclass(frozen=True, slots=True)
class CalendarSettings:
    """Which calendar to write to, as whom, and in which time zone."""

    credentials_json: str
    calendar_id: str
    time_zone: str


@dataclass(frozen=True, slots=True)
class ProjectSettings:
    """The Google Cloud project that holds Firestore and the task queue."""

    project: str


@dataclass(frozen=True, slots=True)
class QueueSettings:
    """Where the webhook queues messages and how Cloud Tasks reaches the private worker."""

    location: str
    queue: str
    worker_url: str
    service_account: str


class SettingsLoader:
    """Reads settings from environment variables one group at a time and stops with a clear error when a required one is missing."""

    def __init__(self, environ: Mapping[str, str] | None = None) -> None:
        self._environ = os.environ if environ is None else environ

    def channels(self) -> tuple[str, ...]:
        """Names of the chat apps the worker answers in, in the order given."""
        names = (name.strip().lower() for name in self._optional(EnvVar.CHANNELS, Defaults.CHANNELS).split(Separator.LIST))
        return tuple(name for name in names if name)

    def whatsapp_webhook(self) -> WhatsAppWebhookSettings:
        """Settings of the public WhatsApp webhook function."""
        return WhatsAppWebhookSettings(
            app_secret=self._require(EnvVar.WA_APP_SECRET),
            verify_token=self._require(EnvVar.WA_VERIFY_TOKEN),
            allowed_senders=self._senders(),
        )

    def whatsapp_api(self) -> WhatsAppApiSettings:
        """Settings for sending replies and downloading voice notes."""
        return WhatsAppApiSettings(
            access_token=self._require(EnvVar.WA_ACCESS_TOKEN),
            phone_number_id=self._require(EnvVar.WA_PHONE_NUMBER_ID),
            graph_version=self._optional(EnvVar.WA_GRAPH_VERSION, Defaults.GRAPH_VERSION),
        )

    def telegram_webhook(self) -> TelegramWebhookSettings:
        """Settings of the public Telegram webhook function."""
        return TelegramWebhookSettings(
            secret_token=self._require(EnvVar.TELEGRAM_WEBHOOK_SECRET),
            allowed_users=self._telegram_users(),
        )

    def telegram_api(self) -> TelegramApiSettings:
        """The bot token, checked here because it becomes part of a web address: a stray space would put it in an error."""
        token = self._require(EnvVar.TELEGRAM_BOT_TOKEN)
        if re.fullmatch(TelegramFormat.TOKEN_PATTERN, token) is None:
            raise ConfigurationError(ErrorMessage.TELEGRAM_TOKEN_INVALID)
        return TelegramApiSettings(bot_token=token)

    def gemini(self) -> GeminiSettings:
        """Settings of the understanding engine."""
        return GeminiSettings(
            api_key=self._require(EnvVar.GEMINI_API_KEY),
            model=self._optional(EnvVar.GEMINI_MODEL, Defaults.GEMINI_MODEL),
            extractor=self._optional(EnvVar.EXTRACTOR, Defaults.EXTRACTOR),
        )

    def calendar(self) -> CalendarSettings:
        """Settings of the Google Calendar writer; the time zone is checked here so a typo fails at start-up."""
        time_zone = self._optional(EnvVar.TIME_ZONE, Defaults.TIME_ZONE)
        try:
            ZoneInfo(time_zone)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ConfigurationError(ErrorMessage.INVALID_TIME_ZONE.format(time_zone)) from error
        return CalendarSettings(
            credentials_json=self._require(EnvVar.GOOGLE_CALENDAR_CREDENTIALS),
            calendar_id=self._optional(EnvVar.CALENDAR_ID, Defaults.CALENDAR_ID),
            time_zone=time_zone,
        )

    def project(self) -> ProjectSettings:
        """The Google Cloud project id."""
        return ProjectSettings(project=self._require(EnvVar.GCP_PROJECT))

    def queue(self) -> QueueSettings:
        """Settings of the Cloud Tasks queue in front of the worker."""
        return QueueSettings(
            location=self._optional(EnvVar.TASKS_LOCATION, Defaults.TASKS_LOCATION),
            queue=self._optional(EnvVar.TASKS_QUEUE, Defaults.TASKS_QUEUE),
            worker_url=self._require(EnvVar.WORKER_URL),
            service_account=self._require(EnvVar.TASKS_SERVICE_ACCOUNT),
        )

    def log_level(self) -> str:
        """Logging level name (INFO by default)."""
        return self._optional(EnvVar.LOG_LEVEL, Defaults.LOG_LEVEL)

    def _require(self, name: str) -> str:
        value = self._environ.get(name, Separator.EMPTY).strip()
        if not value:
            raise ConfigurationError(ErrorMessage.MISSING_SETTING.format(name))
        return value

    def _optional(self, name: str, default: str) -> str:
        value = self._environ.get(name, Separator.EMPTY).strip()
        return value or default

    def _senders(self) -> frozenset[str]:
        senders = PhoneNumber.normalize_list(self._require(EnvVar.ALLOWED_SENDERS))
        if not senders:
            raise ConfigurationError(ErrorMessage.MISSING_SETTING.format(EnvVar.ALLOWED_SENDERS))
        return senders

    def _telegram_users(self) -> frozenset[int]:
        parts = (part.strip() for part in self._require(EnvVar.TELEGRAM_ALLOWED_USERS).split(Separator.LIST))
        try:
            users = frozenset(int(part) for part in parts if part)
        except ValueError as error:
            raise ConfigurationError(ErrorMessage.TELEGRAM_USERS_INVALID) from error
        if not users:
            raise ConfigurationError(ErrorMessage.MISSING_SETTING.format(EnvVar.TELEGRAM_ALLOWED_USERS))
        return users
