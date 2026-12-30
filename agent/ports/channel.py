"""Port: one chat app the agent works with, plus the registry and factory of chat apps."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from agent.core.config import SettingsLoader
from agent.core.decorators import SignatureCheck
from agent.core.registry import Registry
from agent.ports.messenger import Messenger
from agent.ports.webhook import SubscriptionCheck, WebhookParser


@dataclass(frozen=True, slots=True)
class ChannelWebhook:
    """What the public webhook needs to take in one chat app's messages: how to trust, read and filter them."""

    signature_check: SignatureCheck
    challenge: SubscriptionCheck
    parser: WebhookParser
    allowed_senders: frozenset[str]


class Channel(ABC):
    """One chat app: how its messages come in (webhook) and how the agent answers there (messenger).

    Every id a chat app hands over (sender, message, voice note) starts with `id_prefix`, so
    the worker knows where to answer.
    """

    id_prefix: ClassVar[str]

    def __init__(self, settings: SettingsLoader) -> None:
        self._settings = settings

    @abstractmethod
    def webhook(self) -> ChannelWebhook:
        """Build the webhook side, from the webhook function's own secrets."""

    @abstractmethod
    def messenger(self) -> Messenger:
        """Build the answering side, from the worker's own secrets."""


class ChannelRegistry(Registry):
    """Chat apps by name; one joins with @ChannelRegistry.register(ChannelName.X)."""

    entry_type = Channel


class ChannelFactory:
    """Creates the chat app with a given name, so another one can be added without touching the pipeline."""

    def __init__(self, registry: type[ChannelRegistry] = ChannelRegistry) -> None:
        self._registry = registry

    def create(self, name: str, settings: SettingsLoader) -> Channel:
        """Return the chat app registered under `name`."""
        channel_class: type[Channel] = self._registry.resolve(name)
        return channel_class(settings)
