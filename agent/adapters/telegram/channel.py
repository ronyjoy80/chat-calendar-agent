"""Telegram as one of the agent's chat apps."""

from __future__ import annotations

from agent.adapters.telegram.bot_client import TelegramBotClient
from agent.adapters.telegram.ids import TelegramId
from agent.adapters.telegram.messenger import TelegramMessenger
from agent.adapters.telegram.payloads import TelegramMessageBuilder
from agent.adapters.telegram.update_parser import TelegramUpdateParser
from agent.adapters.telegram.webhook_security import NoSubscriptionCheck, TelegramSecretCheck
from agent.constants.channels import ChannelIdPrefix, ChannelName
from agent.ports.channel import Channel, ChannelRegistry, ChannelWebhook
from agent.ports.messenger import Messenger


@ChannelRegistry.register(ChannelName.TELEGRAM)
class TelegramChannel(Channel):
    """Telegram through a bot you create with @BotFather; it needs no company and no review."""

    id_prefix = ChannelIdPrefix.TELEGRAM

    def webhook(self) -> ChannelWebhook:
        settings = self._settings.telegram_webhook()
        return ChannelWebhook(
            signature_check=TelegramSecretCheck(settings.secret_token),
            challenge=NoSubscriptionCheck(),
            parser=TelegramUpdateParser(),
            allowed_senders=frozenset(TelegramId.of(user) for user in settings.allowed_users),
        )

    def messenger(self) -> Messenger:
        return TelegramMessenger(TelegramBotClient(self._settings.telegram_api()), TelegramMessageBuilder())
