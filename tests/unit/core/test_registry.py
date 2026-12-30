"""The generic registry: decorator registration, lookups and the guards against mistakes."""

from __future__ import annotations

import unittest

from agent.constants.errors import ErrorMessage
from agent.core.errors import RegistryError
from agent.core.registry import Registry


class SampleEntry:
    """Base class the sample registry accepts."""


class SampleRegistry(Registry):
    """A registry used only by these tests."""

    entry_type = SampleEntry


class OtherRegistry(Registry):
    """A second registry, to show each subclass keeps its own map."""

    entry_type = SampleEntry


@SampleRegistry.register(1)
class FirstEntry(SampleEntry):
    """Registered under key 1."""


class SecondEntry(SampleEntry):
    """Registered by hand in the tests."""


class NotAnEntry:
    """Does not extend SampleEntry, so the registry must refuse it."""


class RegistryTest(unittest.TestCase):
    """Registry and RegistrationDecorator."""

    def test_decorator_registers_and_returns_the_class(self) -> None:
        self.assertIs(FirstEntry, SampleRegistry.resolve(1))
        self.assertTrue(issubclass(FirstEntry, SampleEntry))

    def test_registering_the_same_class_again_is_accepted(self) -> None:
        SampleRegistry.add(1, FirstEntry)
        self.assertIs(FirstEntry, SampleRegistry.resolve(1))

    def test_a_second_class_under_a_taken_key_is_refused(self) -> None:
        with self.assertRaises(RegistryError):
            SampleRegistry.add(1, SecondEntry)

    def test_a_class_of_the_wrong_type_is_refused(self) -> None:
        with self.assertRaises(RegistryError):
            SampleRegistry.add(2, NotAnEntry)

    def test_an_unknown_key_is_reported_with_the_choices(self) -> None:
        with self.assertRaises(RegistryError) as raised:
            SampleRegistry.resolve(99)
        expected = ErrorMessage.REGISTRY_UNKNOWN_KEY.format(99, SampleRegistry.__name__, 1)
        self.assertEqual(expected, str(raised.exception))

    def test_each_registry_has_its_own_map(self) -> None:
        self.assertIn(1, SampleRegistry.keys())
        self.assertNotIn(1, OtherRegistry.keys())
