"""The composition root builds each piece lazily, once, and only from the settings that piece needs."""

from __future__ import annotations

import logging
import unittest

from agent.adapters.calendar.google_calendar import GoogleCalendarGateway
from agent.adapters.gemini.extractor import GeminiActionItemExtractor
from agent.adapters.whatsapp.messenger import WhatsAppMessenger
from agent.constants.app import Defaults, EnvVar
from agent.core.config import SettingsLoader
from agent.core.container import ServiceContainer
from agent.core.errors import ConfigurationError
from tests.constants.values import SampleValue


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
        self.assertIsInstance(container.messenger, WhatsAppMessenger)
        self.assertIsInstance(container.extractor, GeminiActionItemExtractor)
        self.assertIsInstance(container.calendar, GoogleCalendarGateway)
        self.assertEqual(Defaults.TIME_ZONE, container.zone.key)

    def test_each_piece_is_built_once(self) -> None:
        container = self.container()
        self.assertIs(container.messenger, container.messenger)
        self.assertIs(container.composer, container.composer)

    def test_a_missing_secret_fails_only_the_piece_that_needs_it(self) -> None:
        container = self.container(**{EnvVar.GEMINI_API_KEY: SampleValue.BLANK})
        self.assertIsInstance(container.messenger, WhatsAppMessenger)
        with self.assertRaises(ConfigurationError):
            container.extractor
