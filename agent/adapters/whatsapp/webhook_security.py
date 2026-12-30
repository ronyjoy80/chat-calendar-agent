"""Checks that a webhook call really comes from Meta."""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Mapping

from agent.constants.app import Encoding
from agent.constants.errors import ErrorMessage
from agent.constants.http import HttpHeader
from agent.constants.whatsapp import SignatureFormat, WebhookParam
from agent.core.errors import WebhookRejected
from agent.ports.webhook import SubscriptionCheck


class WebhookSignature:
    """Confirms a webhook body was signed by Meta with the app secret (X-Hub-Signature-256), so nobody else can feed the agent."""

    header = HttpHeader.HUB_SIGNATURE

    def __init__(self, app_secret: str) -> None:
        self._key = app_secret.encode(Encoding.UTF8)

    def expected(self, body: bytes) -> str:
        """Return the header value Meta would send for `body`."""
        digest = hmac.new(self._key, body, hashlib.sha256).hexdigest()
        return SignatureFormat.PREFIX + digest

    def verify(self, body: bytes, signature_header: str | None) -> None:
        """Raise WebhookRejected unless `signature_header` matches `body` (constant-time compare)."""
        if not signature_header:
            raise WebhookRejected(ErrorMessage.SIGNATURE_MISSING.format(self.header))
        # Compared as bytes: compare_digest refuses non-ASCII str, and the header is caller-controlled.
        expected = self.expected(body).encode(Encoding.UTF8)
        if not hmac.compare_digest(expected, signature_header.strip().encode(Encoding.UTF8)):
            raise WebhookRejected(ErrorMessage.SIGNATURE_MISMATCH.format(self.header))


class WebhookChallenge(SubscriptionCheck):
    """Answers Meta's one-time subscription check (GET with hub.mode, hub.verify_token, hub.challenge)."""

    def __init__(self, verify_token: str) -> None:
        self._verify_token = verify_token.encode(Encoding.UTF8)

    def answer(self, query: Mapping[str, str]) -> str:
        """Return hub.challenge when the mode and verify token are right; otherwise raise WebhookRejected."""
        mode = query.get(WebhookParam.MODE)
        token = query.get(WebhookParam.VERIFY_TOKEN)
        challenge = query.get(WebhookParam.CHALLENGE)
        if (
            mode != WebhookParam.SUBSCRIBE
            or token is None
            or challenge is None
            or not hmac.compare_digest(token.encode(Encoding.UTF8), self._verify_token)
        ):
            raise WebhookRejected(ErrorMessage.VERIFY_TOKEN_MISMATCH)
        return challenge
