"""Generic key-to-class registry that new behaviour joins through a class decorator."""

from __future__ import annotations

from collections.abc import Hashable
from typing import Any, ClassVar

from agent.constants.app import Separator
from agent.constants.errors import ErrorMessage
from agent.core.errors import RegistryError


class Registry:
    """Base for key-to-class maps; adding a new kind of behaviour means one new decorated class and no edits to callers.

    Each subclass gets its own empty map through __init_subclass__, and sets `entry_type`
    to the base class every entry must extend.
    """

    entry_type: ClassVar[type] = object
    _entries: ClassVar[dict[Hashable, type]] = {}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls._entries = {}

    @classmethod
    def register(cls, key: Hashable) -> RegistrationDecorator:
        """Return a class decorator that adds the decorated class under `key`."""
        return RegistrationDecorator(cls, key)

    @classmethod
    def add(cls, key: Hashable, entry: type) -> None:
        """Add `entry` under `key`; the same class under the same key is accepted again (module reloads)."""
        if not (isinstance(entry, type) and issubclass(entry, cls.entry_type)):
            raise RegistryError(
                ErrorMessage.REGISTRY_WRONG_TYPE.format(entry, cls.__name__, cls.entry_type.__name__)
            )
        current = cls._entries.get(key)
        if current is entry:
            return
        if current is not None:
            raise RegistryError(ErrorMessage.REGISTRY_DUPLICATE_KEY.format(key, cls.__name__))
        cls._entries[key] = entry

    @classmethod
    def resolve(cls, key: Hashable) -> type:
        """Return the class registered under `key`; an unknown key is answered with the ones to choose from."""
        try:
            return cls._entries[key]
        except KeyError as error:
            choices = Separator.LIST_JOIN.join(sorted(str(choice) for choice in cls.keys()))
            raise RegistryError(ErrorMessage.REGISTRY_UNKNOWN_KEY.format(key, cls.__name__, choices)) from error

    @classmethod
    def keys(cls) -> frozenset[Hashable]:
        """Return every registered key."""
        return frozenset(cls._entries)


class RegistrationDecorator:
    """Class decorator handed out by Registry.register: registers the class and returns it unchanged."""

    def __init__(self, registry: type[Registry], key: Hashable) -> None:
        self._registry = registry
        self._key = key

    def __call__(self, entry: type) -> type:
        self._registry.add(self._key, entry)
        return entry
