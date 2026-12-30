"""Settings are read per group, with defaults, and fail clearly when something required is missing."""

from __future__ import annotations

import unittest

from agent.constants.app import Defaults, EnvVar, Separator
from agent.constants.channels import ChannelName
from agent.core.config import SettingsLoader
from agent.core.errors import ConfigurationError
from tests.constants.settings import SampleSettings
from tests.constants.telegram import TelegramSample
from tests.constants.values import SampleValue


class SettingsLoaderTest(unittest.TestCase):
    """SettingsLoader reads each settings group from the environment."""

    def environment(self, **changes: str) -> dict[str, str]:
        environ = {
            EnvVar.WA_APP_SECRET: SampleValue.APP_SECRET,
            EnvVar.WA_VERIFY_TOKEN: SampleValue.VERIFY_TOKEN,
            EnvVar.ALLOWED_SENDERS: SampleValue.SENDER_LIST,
            EnvVar.WA_ACCESS_TOKEN: SampleValue.ACCESS_TOKEN,
            EnvVar.WA_PHONE_NUMBER_ID: SampleValue.PHONE_NUMBER_ID,
            EnvVar.GEMINI_API_KEY: SampleValue.GEMINI_KEY,
            EnvVar.GOOGLE_CALENDAR_CREDENTIALS: SampleValue.CREDENTIALS_JSON,
            EnvVar.GCP_PROJECT: SampleValue.PROJECT,
            EnvVar.WORKER_URL: SampleValue.WORKER_URL,
            EnvVar.TASKS_SERVICE_ACCOUNT: SampleValue.SERVICE_ACCOUNT,
        }
        environ.update(changes)
        return environ

    def test_webhook_settings_clean_up_the_allowed_numbers(self) -> None:
        settings = SettingsLoader(self.environment()).whatsapp_webhook()
        self.assertEqual(SampleValue.APP_SECRET, settings.app_secret)
        self.assertEqual(frozenset({SampleValue.SENDER, SampleValue.OTHER_SENDER}), settings.allowed_senders)

    def test_optional_settings_fall_back_to_defaults(self) -> None:
        loader = SettingsLoader(self.environment())
        self.assertEqual(Defaults.GRAPH_VERSION, loader.whatsapp_api().graph_version)
        self.assertEqual(Defaults.GEMINI_MODEL, loader.gemini().model)
        self.assertEqual(Defaults.EXTRACTOR, loader.gemini().extractor)
        self.assertEqual(Defaults.CALENDAR_ID, loader.calendar().calendar_id)
        self.assertEqual(Defaults.TIME_ZONE, loader.calendar().time_zone)
        self.assertEqual(Defaults.TASKS_QUEUE, loader.queue().queue)
        self.assertEqual(Defaults.TASKS_LOCATION, loader.queue().location)
        self.assertEqual(Defaults.LOG_LEVEL, loader.log_level())

    def test_given_optional_settings_win(self) -> None:
        environ = self.environment(**{
            EnvVar.WA_GRAPH_VERSION: SampleValue.GRAPH_VERSION,
            EnvVar.GEMINI_MODEL: SampleValue.GEMINI_MODEL,
            EnvVar.LOG_LEVEL: SampleValue.LOG_LEVEL,
        })
        loader = SettingsLoader(environ)
        self.assertEqual(SampleValue.GRAPH_VERSION, loader.whatsapp_api().graph_version)
        self.assertEqual(SampleValue.GEMINI_MODEL, loader.gemini().model)
        self.assertEqual(SampleValue.LOG_LEVEL, loader.log_level())

    def test_each_group_reads_only_its_own_secrets(self) -> None:
        # The webhook function is not given the Gemini key, the calendar token or the WhatsApp token.
        environ = self.environment()
        for name in (EnvVar.GEMINI_API_KEY, EnvVar.GOOGLE_CALENDAR_CREDENTIALS, EnvVar.WA_ACCESS_TOKEN):
            environ.pop(name)
        self.assertEqual(SampleValue.VERIFY_TOKEN, SettingsLoader(environ).whatsapp_webhook().verify_token)

    def test_chat_apps_are_split_and_a_deployment_from_before_the_setting_is_whatsapp(self) -> None:
        self.assertEqual((ChannelName.WHATSAPP,), SettingsLoader({}).channels())
        both = SettingsLoader({EnvVar.CHANNELS: SampleValue.BOTH_CHANNELS}).channels()
        self.assertEqual((ChannelName.TELEGRAM, ChannelName.WHATSAPP), both)

    def test_missing_required_setting_is_an_error(self) -> None:
        environ = self.environment()
        environ.pop(EnvVar.WA_APP_SECRET)
        with self.assertRaises(ConfigurationError):
            SettingsLoader(environ).whatsapp_webhook()

    def test_blank_required_setting_is_an_error(self) -> None:
        environ = self.environment(**{EnvVar.WA_VERIFY_TOKEN: SampleValue.BLANK})
        with self.assertRaises(ConfigurationError):
            SettingsLoader(environ).whatsapp_webhook()

    def test_an_allow_list_with_no_numbers_is_an_error(self) -> None:
        environ = self.environment(**{EnvVar.ALLOWED_SENDERS: SampleValue.BLANK})
        with self.assertRaises(ConfigurationError):
            SettingsLoader(environ).whatsapp_webhook()

    def test_an_unknown_time_zone_is_an_error(self) -> None:
        environ = self.environment(**{EnvVar.TIME_ZONE: SampleValue.BAD_TIME_ZONE})
        with self.assertRaises(ConfigurationError):
            SettingsLoader(environ).calendar()


class TelegramSettingsTest(unittest.TestCase):
    """The bot token and the allowed users are checked when they are read."""

    def loader(self, **changes: str) -> SettingsLoader:
        environ = {**SampleSettings.WEBHOOKS, EnvVar.TELEGRAM_BOT_TOKEN: TelegramSample.BOT_TOKEN}
        return SettingsLoader({**environ, **changes})

    def test_webhook_settings_split_the_allowed_users(self) -> None:
        settings = self.loader(**{EnvVar.TELEGRAM_ALLOWED_USERS: TelegramSample.USER_LIST}).telegram_webhook()
        self.assertEqual(frozenset({TelegramSample.USER_ID, TelegramSample.STRANGER_ID}), settings.allowed_users)
        self.assertEqual(TelegramSample.WEBHOOK_SECRET, settings.secret_token)

    def test_names_blanks_or_nobody_on_the_list_is_an_error(self) -> None:
        for users in (TelegramSample.USER_NAME_LIST, SampleValue.BLANK, Separator.LIST):
            with self.subTest(users=users), self.assertRaises(ConfigurationError):
                self.loader(**{EnvVar.TELEGRAM_ALLOWED_USERS: users}).telegram_webhook()

    def test_the_bot_token_is_checked_and_never_shown(self) -> None:
        self.assertEqual(TelegramSample.BOT_TOKEN, self.loader().telegram_api().bot_token)
        for token in TelegramSample.BAD_TOKENS:
            with self.subTest(token=token), self.assertRaises(ConfigurationError) as raised:
                self.loader(**{EnvVar.TELEGRAM_BOT_TOKEN: token}).telegram_api()
            self.assertNotIn(token, str(raised.exception))
