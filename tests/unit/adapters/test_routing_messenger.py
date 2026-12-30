"""Each answer goes to the chat app the message came from."""

from __future__ import annotations

import unittest

from agent.adapters.routing_messenger import RoutingMessenger
from agent.constants.channels import ChannelIdPrefix
from agent.constants.replies import ButtonLabel, Emoji
from agent.core.errors import PermanentIntegrationError
from agent.domain.models import ReplyButton
from tests.constants.values import SampleText, SampleValue
from tests.support.fakes import FakeMessenger


class RoutingMessengerTest(unittest.TestCase):
    """RoutingMessenger picks the chat app by the id's prefix."""

    def setUp(self) -> None:
        self.whatsapp = FakeMessenger()
        self.telegram = FakeMessenger()
        self.messenger = RoutingMessenger(
            {ChannelIdPrefix.WHATSAPP: self.whatsapp, ChannelIdPrefix.TELEGRAM: self.telegram}
        )

    def use(self, messenger: RoutingMessenger, prefix: str) -> None:
        messenger.mark_read(prefix + SampleValue.MESSAGE_ID)
        messenger.download_media(prefix + SampleValue.MEDIA_ID)
        messenger.send_text(prefix + SampleValue.SENDER, SampleText.MESSAGE)
        messenger.send_buttons(
            prefix + SampleValue.SENDER, SampleText.MESSAGE, [ReplyButton(SampleValue.MESSAGE_ID, ButtonLabel.YES)]
        )
        messenger.react(prefix + SampleValue.SENDER, prefix + SampleValue.MESSAGE_ID, Emoji.DONE)

    def calls(self, messenger: FakeMessenger) -> list[int]:
        return [len(found) for found in (messenger.read, messenger.downloads, messenger.replies, messenger.reactions)]

    def test_every_call_reaches_only_the_right_chat_app(self) -> None:
        self.use(self.messenger, ChannelIdPrefix.TELEGRAM)
        self.assertEqual([1, 1, 2, 1], self.calls(self.telegram))
        self.assertEqual([0, 0, 0, 0], self.calls(self.whatsapp))
        self.use(self.messenger, ChannelIdPrefix.WHATSAPP)
        self.assertEqual([1, 1, 2, 1], self.calls(self.whatsapp))
        self.assertEqual([1, 1, 2, 1], self.calls(self.telegram))

    def test_a_chat_app_that_is_not_set_up_is_a_final_failure_without_the_id(self) -> None:
        messenger = RoutingMessenger({ChannelIdPrefix.TELEGRAM: self.telegram})
        with self.assertRaises(PermanentIntegrationError) as raised:
            messenger.send_text(SampleValue.SENDER, SampleText.MESSAGE)
        self.assertNotIn(SampleValue.SENDER, str(raised.exception))
