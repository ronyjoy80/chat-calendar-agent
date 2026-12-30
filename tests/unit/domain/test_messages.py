"""Phone number clean-up and the message format between webhook and worker."""

from __future__ import annotations

import unittest

from agent.constants.categories import MessageKind
from agent.core.errors import PermanentIntegrationError
from agent.domain.codec import InboundMessageCodec
from agent.domain.phone import PhoneNumber
from tests.constants.values import SampleText, SampleValue
from tests.support.samples import SampleData


class PhoneNumberTest(unittest.TestCase):
    """PhoneNumber compares numbers by digits only."""

    def test_formatting_is_removed(self) -> None:
        self.assertEqual(SampleValue.SENDER, PhoneNumber.normalize(SampleValue.SENDER_FORMATTED))

    def test_list_is_split_and_blanks_skipped(self) -> None:
        self.assertEqual(
            frozenset({SampleValue.SENDER, SampleValue.OTHER_SENDER}),
            PhoneNumber.normalize_list(SampleValue.SENDER_LIST),
        )


class InboundMessageCodecTest(unittest.TestCase):
    """InboundMessageCodec round-trips a message and refuses a broken body."""

    def setUp(self) -> None:
        self.codec = InboundMessageCodec()

    def test_every_field_survives_the_trip(self) -> None:
        for message in (
            SampleData.message(forwarded=True),
            SampleData.voice_message(),
            SampleData.message(kind=MessageKind.BUTTON_REPLY, text=None, button_id=SampleValue.MESSAGE_ID),
        ):
            with self.subTest(kind=message.kind):
                self.assertEqual(message, self.codec.decode(self.codec.encode(message)))

    def test_broken_bodies_are_permanent_failures(self) -> None:
        for body in (SampleText.NOT_JSON, SampleText.JSON_LIST, SampleText.INVALID_UTF8):
            with self.subTest(body=body), self.assertRaises(PermanentIntegrationError):
                self.codec.decode(body)
