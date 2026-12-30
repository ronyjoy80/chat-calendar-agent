"""WhatsApp as one of the agent's chat apps."""

from __future__ import annotations

from agent.adapters.whatsapp.graph_client import GraphHttpClient
from agent.adapters.whatsapp.messenger import WhatsAppMessenger
from agent.adapters.whatsapp.payloads import GraphMessageBuilder
from agent.adapters.whatsapp.webhook_parser import WebhookPayloadParser
from agent.adapters.whatsapp.webhook_security import WebhookChallenge, WebhookSignature
from agent.constants.channels import ChannelIdPrefix, ChannelName
from agent.ports.channel import Channel, ChannelRegistry, ChannelWebhook
from agent.ports.messenger import Messenger


@ChannelRegistry.register(ChannelName.WHATSAPP)
class WhatsAppChannel(Channel):
    """WhatsApp through Meta's Cloud API: a business number people write to."""

    id_prefix = ChannelIdPrefix.WHATSAPP

    def webhook(self) -> ChannelWebhook:
        settings = self._settings.whatsapp_webhook()
        return ChannelWebhook(
            signature_check=WebhookSignature(settings.app_secret),
            challenge=WebhookChallenge(settings.verify_token),
            parser=WebhookPayloadParser(),
            allowed_senders=settings.allowed_senders,
        )

    def messenger(self) -> Messenger:
        settings = self._settings.whatsapp_api()
        return WhatsAppMessenger(GraphHttpClient(settings), GraphMessageBuilder(), settings.phone_number_id)
