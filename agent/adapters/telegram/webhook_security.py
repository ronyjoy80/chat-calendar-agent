"""Checks that a webhook call really comes from Telegram."""

from __future__ import annotations

import hmac
from collections.abc import Mapping

from agent.constants.app import Encoding
from agent.constants.errors import ErrorMessage
from agent.constants.http import HttpHeader, HttpStatus
from agent.core.errors import WebhookRejected
from agent.ports.webhook import SubscriptionCheck


class TelegramSecretCheck:
    """Confirms a call carries the secret only Telegram was given (with setWebhook), so nobody else can feed the agent."""

    header = HttpHeader.TELEGRAM_SECRET

    def __init__(self, secret_token: str) -> None:
        self._secret = secret_token.encode(Encoding.UTF8)

    def verify(self, body: bytes, signature_header: str | None) -> None:
        """Raise WebhookRejected unless `signature_header` is the secret (constant-time compare)."""
        if not signature_header:
            raise WebhookRejected(ErrorMessage.SIGNATURE_MISSING.format(self.header))
        if not hmac.compare_digest(self._secret, signature_header.encode(Encoding.UTF8)):
            raise WebhookRejected(ErrorMessage.SIGNATURE_MISMATCH.format(self.header))


class NoSubscriptionCheck(SubscriptionCheck):
    """Refuses GET calls: Telegram learns the address through setWebhook and never checks it with a GET."""

    def answer(self, query: Mapping[str, str]) -> str:
        raise WebhookRejected(ErrorMessage.NO_SUBSCRIPTION_CHECK, HttpStatus.METHOD_NOT_ALLOWED)
