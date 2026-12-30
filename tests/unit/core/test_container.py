"""The composition root builds each piece lazily, once, and only from the settings that piece needs."""

from __future__ import annotations

import logging
import unittest

from agent.adapters.calendar.google_calendar import GoogleCalendarGateway
from agent.adapters.gemini.extractor import GeminiActionItemExtractor
from agent.adapters.routing_messenger import RoutingMessenger
from agent.constants.app import Defaults, EnvVar
from agent.constants.channels import ChannelName
from agent.core.config import SettingsLoader
from agent.core.container import ServiceContainer
from agent.core.errors import ConfigurationError, RegistryError
from tests.constants.settings import SampleSettings
from tests.constants.telegram import TelegramSample
from tests.constants.values import SampleValue
from tests.support.fakes import FakeLedger, FakeQueue


class ServiceContainerTest(unittest.TestCase):
    """ServiceContainer: lazy, cached, and strict about missing settings only when they are used."""

    def setUp(self) -> None:
        # The container points the root logger at stdout; put the test runner's logging back afterwards.
        root = logging.getLogger()
        self.addCleanup(self.restore_logging, list(root.handlers), root.level)

    def restore_logging(self, handlers: list[logging.Handler], level: int) -> None:
        root = logging.getLogger()
        root.handlers = handlers
        root.setLevel(level)

    def container(self, **environ: str) -> ServiceContainer:
        values = {
            EnvVar.WA_ACCESS_TOKEN: SampleValue.ACCESS_TOKEN,
            EnvVar.WA_PHONE_NUMBER_ID: SampleValue.PHONE_NUMBER_ID,
            EnvVar.GEMINI_API_KEY: SampleValue.GEMINI_KEY,
            EnvVar.GOOGLE_CALENDAR_CREDENTIALS: SampleValue.CREDENTIALS_JSON,
        }
        values.update(environ)
        return ServiceContainer(SettingsLoader(values))

    def test_building_the_container_needs_no_settings(self) -> None:
        ServiceContainer(SettingsLoader({}))

    def test_worker_pieces_are_built_from_settings(self) -> None:
        container = self.container()
        self.assertIsInstance(container.messenger, RoutingMessenger)
        self.assertIsInstance(container.extractor, GeminiActionItemExtractor)
        self.assertIsInstance(container.calendar, GoogleCalendarGateway)
        self.assertEqual(Defaults.TIME_ZONE, container.zone.key)

    def test_each_piece_is_built_once(self) -> None:
        container = self.container()
        self.assertIs(container.messenger, container.messenger)
        self.assertIs(container.composer, container.composer)

    def test_a_missing_secret_fails_only_the_piece_that_needs_it(self) -> None:
        container = self.container(**{EnvVar.GEMINI_API_KEY: SampleValue.BLANK})
        self.assertIsInstance(container.messenger, RoutingMessenger)
        with self.assertRaises(ConfigurationError):
            container.extractor

    def test_an_unknown_chat_app_is_answered_with_the_ones_to_choose_from(self) -> None:
        container = self.container(**{EnvVar.CHANNELS: SampleValue.UNKNOWN_CHANNEL})
        with self.assertRaises(RegistryError) as raised:
            container.messenger
        self.assertIn(ChannelName.WHATSAPP, str(raised.exception))

    def test_telegram_alone_needs_no_whatsapp_secrets(self) -> None:
        environ = {EnvVar.CHANNELS: ChannelName.TELEGRAM, EnvVar.TELEGRAM_BOT_TOKEN: TelegramSample.BOT_TOKEN}
        self.assertIsInstance(ServiceContainer(SettingsLoader(environ)).messenger, RoutingMessenger)
        with self.assertRaises(ConfigurationError):
            ServiceContainer(SettingsLoader({EnvVar.CHANNELS: ChannelName.TELEGRAM})).messenger

    def test_each_webhook_is_built_once_from_its_own_settings(self) -> None:
        container = self.container(**SampleSettings.WEBHOOKS)
        # Stand-ins for the two Google Cloud clients, which ask for a sign-in when they are built.
        container.ledger = FakeLedger()
        container.queue = FakeQueue()
        telegram = container.webhook_endpoint(ChannelName.TELEGRAM)
        self.assertIs(telegram, container.webhook_endpoint(ChannelName.TELEGRAM))
        self.assertIsNot(telegram, container.webhook_endpoint(ChannelName.WHATSAPP))
