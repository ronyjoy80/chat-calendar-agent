"""Only Meta can post to the webhook, and only with the right verify token can it subscribe."""

from __future__ import annotations

import unittest

from agent.adapters.whatsapp.webhook_security import WebhookChallenge, WebhookSignature
from agent.constants.http import HttpStatus
from agent.constants.whatsapp import WebhookParam
from agent.core.errors import WebhookRejected
from tests.constants.values import SampleText, SampleValue
from tests.constants.webhook import WebhookSample


class WebhookSignatureTest(unittest.TestCase):
    """WebhookSignature checks X-Hub-Signature-256 against the app secret."""

    def setUp(self) -> None:
        self.signature = WebhookSignature(SampleValue.APP_SECRET)
        self.body = SampleText.MESSAGE.encode()

    def test_meta_signature_is_accepted(self) -> None:
        self.signature.verify(self.body, self.signature.expected(self.body))

    def test_surrounding_spaces_are_ignored(self) -> None:
        padded = SampleValue.BLANK + self.signature.expected(self.body) + SampleValue.BLANK
        self.signature.verify(self.body, padded)

    def test_signature_from_another_secret_is_refused(self) -> None:
        forged = WebhookSignature(SampleValue.VERIFY_TOKEN).expected(self.body)
        with self.assertRaises(WebhookRejected) as raised:
            self.signature.verify(self.body, forged)
        self.assertEqual(HttpStatus.FORBIDDEN, raised.exception.status)

    def test_changed_body_is_refused(self) -> None:
        with self.assertRaises(WebhookRejected):
            self.signature.verify(self.body + self.body, self.signature.expected(self.body))

    def test_missing_or_odd_headers_are_refused(self) -> None:
        for header in (None, SampleValue.BLANK.strip(), WebhookSample.NON_ASCII_SIGNATURE):
            with self.subTest(header=header), self.assertRaises(WebhookRejected):
                self.signature.verify(self.body, header)


class WebhookChallengeTest(unittest.TestCase):
    """WebhookChallenge answers Meta's one-time subscription check."""

    def setUp(self) -> None:
        self.challenge = WebhookChallenge(SampleValue.VERIFY_TOKEN)

    def query(self, **changes: str | None) -> dict[str, str]:
        query = {
            WebhookParam.MODE: WebhookParam.SUBSCRIBE,
            WebhookParam.VERIFY_TOKEN: SampleValue.VERIFY_TOKEN,
            WebhookParam.CHALLENGE: WebhookSample.CHALLENGE,
        }
        for name, value in changes.items():
            key = WebhookSample.QUERY_KEYS[name]
            if value is None:
                query.pop(key)
            else:
                query[key] = value
        return query

    def test_right_token_gets_the_challenge_back(self) -> None:
        self.assertEqual(WebhookSample.CHALLENGE, self.challenge.answer(self.query()))

    def test_wrong_token_mode_or_missing_challenge_is_refused(self) -> None:
        for query in (
            self.query(token=SampleValue.APP_SECRET),
            self.query(token=None),
            self.query(mode=WebhookSample.OTHER_MODE),
            self.query(challenge=None),
            self.query(token=WebhookSample.NON_ASCII_SIGNATURE),
        ):
            with self.subTest(query=query), self.assertRaises(WebhookRejected):
                self.challenge.answer(query)
