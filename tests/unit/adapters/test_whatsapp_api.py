"""Calls to Meta's Graph API: the client, the message bodies, and the Messenger built on them."""

from __future__ import annotations

import unittest

from agent.adapters.whatsapp.graph_client import GraphHttpClient
from agent.adapters.whatsapp.messenger import WhatsAppMessenger
from agent.adapters.whatsapp.payloads import GraphMessageBuilder
from agent.constants.audio import AudioType
from agent.constants.http import HttpHeader
from agent.constants.limits import Limit
from agent.constants.replies import ButtonLabel, Emoji, ReplyText
from agent.constants.whatsapp import GraphApi, WhatsAppField, WhatsAppMessageType, WhatsAppValue
from agent.core.config import WhatsAppApiSettings
from agent.core.errors import PermanentIntegrationError
from agent.domain.models import ReplyButton
from tests.constants.adapters import GraphSample, HttpSample
from tests.constants.values import SampleText, SampleValue
from tests.support.doubles import FakeGraph, FakeOpener


class GraphHttpClientTest(unittest.TestCase):
    """GraphHttpClient calls the right Graph API address with the bot's token."""

    def client(self, answer: bytes) -> tuple[GraphHttpClient, FakeOpener]:
        settings = WhatsAppApiSettings(SampleValue.ACCESS_TOKEN, SampleValue.PHONE_NUMBER_ID, SampleValue.GRAPH_VERSION)
        opener = FakeOpener(answer)
        return GraphHttpClient(settings, opener), opener  # type: ignore[arg-type]

    def test_every_call_carries_the_token(self) -> None:
        client, opener = self.client(GraphSample.OK_JSON)
        client.post_json(GraphSample.PATH, {WhatsAppField.TO: SampleValue.SENDER})
        client.get_json(GraphSample.PATH)
        client.get_audio(GraphSample.MEDIA_URL, None)
        self.assertEqual([GraphSample.URL, GraphSample.URL, GraphSample.MEDIA_URL], [r.full_url for r in opener.requests])
        self.assertEqual({GraphSample.BEARER}, {r.get_header(HttpHeader.AUTHORIZATION) for r in opener.requests})


class GraphMessageBuilderTest(unittest.TestCase):
    """GraphMessageBuilder writes the JSON WhatsApp expects."""

    def setUp(self) -> None:
        self.builder = GraphMessageBuilder()

    def test_text_reply(self) -> None:
        body = self.builder.text(SampleValue.SENDER, SampleText.MESSAGE)
        self.assertEqual(WhatsAppValue.PRODUCT, body[WhatsAppField.MESSAGING_PRODUCT])
        self.assertEqual(SampleValue.SENDER, body[WhatsAppField.TO])
        self.assertEqual(WhatsAppMessageType.TEXT, body[WhatsAppField.TYPE])
        self.assertEqual(SampleText.MESSAGE, body[WhatsAppField.TEXT][WhatsAppField.BODY])

    def test_up_to_three_short_answers_are_reply_buttons(self) -> None:
        buttons = [ReplyButton(SampleValue.MESSAGE_ID, ButtonLabel.YES), ReplyButton(SampleValue.OTHER_MESSAGE_ID, ButtonLabel.NO)]
        body = self.builder.buttons(SampleValue.SENDER, SampleText.MESSAGE, buttons)
        interactive = body[WhatsAppField.INTERACTIVE]
        sent = interactive[WhatsAppField.ACTION][WhatsAppField.BUTTONS]
        self.assertEqual(WhatsAppValue.INTERACTIVE_BUTTON, interactive[WhatsAppField.TYPE])
        self.assertEqual(SampleText.MESSAGE, interactive[WhatsAppField.BODY][WhatsAppField.TEXT])
        self.assertEqual([SampleValue.MESSAGE_ID, SampleValue.OTHER_MESSAGE_ID], [b[WhatsAppField.REPLY][WhatsAppField.ID] for b in sent])
        self.assertEqual([ButtonLabel.YES, ButtonLabel.NO], [b[WhatsAppField.REPLY][WhatsAppField.TITLE] for b in sent])

    def test_long_or_many_answers_become_a_list(self) -> None:
        many = [ReplyButton(str(number), ButtonLabel.YES) for number in range(Limit.MAX_LIST_ROWS + 2)]
        long = [ReplyButton(SampleValue.MESSAGE_ID, SampleText.LONG_OPTION)]
        for buttons in (many, long):
            with self.subTest(count=len(buttons)):
                interactive = self.builder.buttons(SampleValue.SENDER, SampleText.MESSAGE, buttons)[WhatsAppField.INTERACTIVE]
                action = interactive[WhatsAppField.ACTION]
                rows = action[WhatsAppField.SECTIONS][0][WhatsAppField.ROWS]
                self.assertEqual(WhatsAppValue.INTERACTIVE_LIST, interactive[WhatsAppField.TYPE])
                self.assertEqual(ButtonLabel.CHOOSE, action[WhatsAppField.BUTTON])
                self.assertEqual(min(len(buttons), Limit.MAX_LIST_ROWS), len(rows))
                self.assertTrue(all(len(row[WhatsAppField.TITLE]) <= Limit.ROW_TITLE_CHARS for row in rows))

    def test_a_long_answer_is_shown_whole_under_its_cut_title(self) -> None:
        buttons = [ReplyButton(SampleValue.MESSAGE_ID, SampleText.LONG_OPTION)]
        interactive = self.builder.buttons(SampleValue.SENDER, SampleText.MESSAGE, buttons)[WhatsAppField.INTERACTIVE]
        row = interactive[WhatsAppField.ACTION][WhatsAppField.SECTIONS][0][WhatsAppField.ROWS][0]
        self.assertEqual(SampleValue.MESSAGE_ID, row[WhatsAppField.ID])
        self.assertTrue(row[WhatsAppField.TITLE].endswith(ReplyText.ELLIPSIS))
        self.assertEqual(SampleText.LONG_OPTION, row[WhatsAppField.DESCRIPTION])

    def test_reaction_and_read_receipt(self) -> None:
        reaction = self.builder.reaction(SampleValue.SENDER, SampleValue.MESSAGE_ID, Emoji.DONE)
        self.assertEqual(Emoji.DONE, reaction[WhatsAppField.REACTION][WhatsAppField.EMOJI])
        receipt = self.builder.read_receipt(SampleValue.MESSAGE_ID)
        self.assertEqual(WhatsAppValue.STATUS_READ, receipt[WhatsAppField.STATUS])
        self.assertEqual(SampleValue.MESSAGE_ID, receipt[WhatsAppField.MESSAGE_ID])

    def test_long_replies_are_cut_to_whatsapps_limit(self) -> None:
        body = self.builder.text(SampleValue.SENDER, HttpSample.LONG_REPLY_CHARACTER * (Limit.MAX_REPLY_CHARS + 5))
        self.assertEqual(Limit.MAX_REPLY_CHARS, len(body[WhatsAppField.TEXT][WhatsAppField.BODY]))


class WhatsAppMessengerTest(unittest.TestCase):
    """WhatsAppMessenger sends through the bot's number and downloads voice notes safely."""

    def messenger(self, graph: FakeGraph) -> WhatsAppMessenger:
        return WhatsAppMessenger(graph, GraphMessageBuilder(), SampleValue.PHONE_NUMBER_ID)  # type: ignore[arg-type]

    def media(self, **changes: object) -> dict[str, object]:
        meta: dict[str, object] = {
            WhatsAppField.URL: GraphSample.MEDIA_URL,
            WhatsAppField.MIME_TYPE: SampleValue.MIME_OGG_WITH_CODEC,
            WhatsAppField.FILE_SIZE: len(SampleValue.AUDIO_BYTES),
        }
        meta.update(changes)
        return meta

    def test_voice_note_download_keeps_the_bare_mime_type(self) -> None:
        graph = FakeGraph(self.media(), SampleValue.AUDIO_BYTES)
        with self.assertLogs():
            clip = self.messenger(graph).download_media(SampleValue.MEDIA_ID)
        self.assertEqual([GraphApi.MEDIA_PATH.format(media_id=SampleValue.MEDIA_ID)], graph.lookups)
        self.assertEqual(SampleValue.AUDIO_BYTES, clip.data)
        self.assertEqual(SampleValue.MIME_OGG, clip.mime_type)

    def test_missing_mime_type_defaults_to_ogg(self) -> None:
        graph = FakeGraph(self.media(**{WhatsAppField.MIME_TYPE: None}), SampleValue.AUDIO_BYTES)
        with self.assertLogs():
            self.assertEqual(AudioType.OGG, self.messenger(graph).download_media(SampleValue.MEDIA_ID).mime_type)

    def test_the_size_meta_states_is_checked_with_the_download(self) -> None:
        graph = FakeGraph(self.media(), SampleValue.AUDIO_BYTES)
        with self.assertLogs():
            self.messenger(graph).download_media(SampleValue.MEDIA_ID)
        self.assertEqual([(GraphSample.MEDIA_URL, len(SampleValue.AUDIO_BYTES))], graph.downloads)

    def test_missing_media_address_is_permanent(self) -> None:
        graph = FakeGraph(self.media(**{WhatsAppField.URL: None}))
        with self.assertLogs(), self.assertRaises(PermanentIntegrationError):
            self.messenger(graph).download_media(SampleValue.MEDIA_ID)

    def test_replies_reactions_and_receipts_go_to_the_messages_path(self) -> None:
        graph = FakeGraph()
        messenger = self.messenger(graph)
        with self.assertLogs():
            messenger.send_text(SampleValue.SENDER, SampleText.MESSAGE)
            messenger.send_buttons(SampleValue.SENDER, SampleText.MESSAGE, [ReplyButton(SampleValue.MESSAGE_ID, ButtonLabel.UNDO)])
            messenger.react(SampleValue.SENDER, SampleValue.MESSAGE_ID, Emoji.DONE)
        messenger.mark_read(SampleValue.MESSAGE_ID)
        self.assertEqual({GraphSample.PATH}, {path for path, _ in graph.posts})
        kinds = [body.get(WhatsAppField.TYPE, WhatsAppValue.STATUS_READ) for _, body in graph.posts]
        expected = [WhatsAppMessageType.TEXT, WhatsAppMessageType.INTERACTIVE, WhatsAppMessageType.REACTION]
        self.assertEqual(expected + [WhatsAppValue.STATUS_READ], kinds)
