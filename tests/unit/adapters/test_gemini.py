"""The Gemini extractor, its answer schema, and the prompt it is given (with what the agent remembers)."""

from __future__ import annotations

import unittest
from string import Template

from google.genai import errors as genai_errors
from google.genai import types

from agent.adapters.gemini.extractor import GeminiActionItemExtractor
from agent.adapters.gemini.schema import ExtractionSchema
from agent.constants.app import Defaults, ExtractorName
from agent.constants.categories import ColourWord, Intent, TaskCategory
from agent.constants.gemini import ExtractionField, GeminiText, MimeType, PromptField
from agent.constants.http import HttpStatus
from agent.constants.limits import Limit
from agent.core.errors import ExtractionError, PermanentIntegrationError, TransientIntegrationError
from agent.domain.change_requests import ExtractionAnswerReader
from agent.domain.models import AudioClip, ConversationState, ExtractionRequest, Scratchpad
from agent.ports.extractor import ExtractorConfig, ExtractorFactory
from agent.prompts.template import PromptTemplate
from tests.constants.adapters import ExtractorCall, ModelSample
from tests.constants.values import SampleText, SampleTime, SampleValue
from tests.support.doubles import FakeGenaiClient, NoSleep
from tests.support.namespaces import NamespaceMembers
from tests.support.samples import SampleData


class ExtractionSchemaTest(unittest.TestCase):
    """The answer schema lists exactly the agent's intents and categories."""

    def test_enums_match_the_code(self) -> None:
        schema = ExtractionSchema().build()
        item = schema.properties[ExtractionField.ITEMS].items
        self.assertEqual([category.value for category in TaskCategory], item.properties[ExtractionField.CATEGORY].enum)
        self.assertEqual([intent.value for intent in Intent], item.properties[ExtractionField.INTENT].enum)
        self.assertEqual([colour.value for colour in ColourWord], item.properties[ExtractionField.COLOUR].enum)
        self.assertTrue(item.properties[ExtractionField.COLOUR].nullable)
        self.assertEqual(types.Type.OBJECT, schema.type)
        self.assertIn(ExtractionField.CONFIDENCE, item.required)
        self.assertNotIn(ExtractionField.TITLE, item.required)

    def test_answer_may_carry_a_question_and_options(self) -> None:
        schema = ExtractionSchema().build()
        self.assertTrue(schema.properties[ExtractionField.QUESTION].nullable)
        self.assertEqual(types.Type.ARRAY, schema.properties[ExtractionField.OPTIONS].type)
        self.assertEqual([ExtractionField.ITEMS], schema.required)


class PromptTemplateTest(unittest.TestCase):
    """The prompt fills in now, the zone and the categories, and has no other placeholders."""

    def test_render_fills_every_placeholder(self) -> None:
        rendered = PromptTemplate().render(SampleData.now(), SampleData.zone())
        self.assertIn(Defaults.TIME_ZONE, rendered)
        self.assertIn(SampleData.now().date().isoformat(), rendered)
        for category in TaskCategory:
            self.assertIn(category.value, rendered)
        for colour in ColourWord:
            self.assertIn(colour.value, rendered)

    def test_render_includes_what_the_agent_remembers(self) -> None:
        waiting = Scratchpad(SampleValue.MESSAGE_ID, SampleData.now(), question=SampleText.QUESTION, options=(SampleText.OPTION,))
        state = ConversationState(memory=(SampleData.entry(title=SampleText.NEW_TITLE),), scratchpad=waiting)
        rendered = PromptTemplate().render(SampleData.now(), SampleData.zone(), state)
        self.assertIn(SampleText.NEW_TITLE, rendered)
        self.assertIn(SampleText.QUESTION, rendered)
        self.assertIn(SampleText.OPTION, rendered)

    def test_prompt_uses_exactly_the_known_placeholders(self) -> None:
        template = Template(PromptTemplate().text)
        self.assertTrue(template.is_valid())
        self.assertEqual(set(NamespaceMembers.of(PromptField).values()), set(template.get_identifiers()))


class GeminiActionItemExtractorTest(unittest.TestCase):
    """GeminiActionItemExtractor asks for structured JSON and reads it safely."""

    def extractor(self, *outcomes: str | None | Exception) -> tuple[GeminiActionItemExtractor, FakeGenaiClient]:
        client = FakeGenaiClient(*outcomes)
        extractor = GeminiActionItemExtractor(
            client, SampleValue.GEMINI_MODEL, PromptTemplate(), ExtractionAnswerReader(), ExtractionSchema().build()
        )
        return extractor, client

    def request(self, audio: AudioClip | None = None, memory: ConversationState | None = None) -> ExtractionRequest:
        text = None if audio is not None else SampleText.MESSAGE
        state = memory or ConversationState()
        return ExtractionRequest(text=text, audio=audio, now=SampleData.now(), zone=SampleData.zone(), memory=state)

    def test_text_request_and_answer(self) -> None:
        extractor, client = self.extractor(ModelSample.ITEMS_JSON)
        with self.assertLogs():
            result = extractor.extract(self.request())
        call = client.models.calls[0]
        self.assertEqual(SampleValue.GEMINI_MODEL, call[ExtractorCall.MODEL])
        self.assertEqual([GeminiText.TEXT_MESSAGE.format(SampleText.MESSAGE)], call[ExtractorCall.CONTENTS])
        config = call[ExtractorCall.CONFIG]
        self.assertEqual(MimeType.JSON, config.response_mime_type)
        self.assertEqual(Limit.GEMINI_TEMPERATURE, config.temperature)
        items = [request.item for request in result.requests if request.item is not None]
        self.assertEqual([ModelSample.BILL_TITLE], [item.title for item in items])
        self.assertEqual(SampleData.day(SampleTime.SATURDAY), items[0].day)
        self.assertEqual(SampleText.TRANSCRIPT, result.transcript)

    def test_memory_goes_into_the_system_prompt(self) -> None:
        extractor, client = self.extractor(ModelSample.NO_ITEMS_JSON)
        memory = ConversationState(memory=(SampleData.entry(title=SampleText.NEW_TITLE),))
        with self.assertLogs():
            extractor.extract(self.request(memory=memory))
        self.assertIn(SampleText.NEW_TITLE, client.models.calls[0][ExtractorCall.CONFIG].system_instruction)

    def test_a_question_comes_back_with_its_options(self) -> None:
        extractor, _ = self.extractor(ModelSample.QUESTION_JSON)
        with self.assertLogs():
            result = extractor.extract(self.request())
        self.assertEqual(SampleText.QUESTION, result.question)
        self.assertEqual((SampleText.OPTION, SampleText.OTHER_OPTION), result.options)
        self.assertEqual((), result.requests)

    def test_voice_note_is_sent_as_audio(self) -> None:
        extractor, client = self.extractor(ModelSample.NO_ITEMS_JSON)
        with self.assertLogs():
            result = extractor.extract(self.request(AudioClip(SampleValue.AUDIO_BYTES, SampleValue.MIME_OGG)))
        contents = client.models.calls[0][ExtractorCall.CONTENTS]
        self.assertEqual(SampleValue.AUDIO_BYTES, contents[0].inline_data.data)
        self.assertEqual(SampleValue.MIME_OGG, contents[0].inline_data.mime_type)
        self.assertEqual(GeminiText.AUDIO_MESSAGE, contents[1])
        self.assertEqual((), result.requests)
        self.assertIsNone(result.transcript)

    def test_unreadable_answers_are_extraction_errors(self) -> None:
        for answer in (None, ModelSample.EMPTY, ModelSample.NOT_JSON, ModelSample.LIST_JSON):
            extractor, _ = self.extractor(answer)
            with self.subTest(answer=answer), self.assertLogs(), self.assertRaises(ExtractionError):
                extractor.extract(self.request())

    def test_busy_or_rate_limited_model_is_passing(self) -> None:
        for code in (HttpStatus.TOO_MANY_REQUESTS, HttpStatus.SERVICE_UNAVAILABLE):
            extractor, client = self.extractor(genai_errors.APIError(code, {}))
            with self.subTest(code=code), NoSleep(), self.assertLogs(), self.assertRaises(TransientIntegrationError):
                extractor.extract(self.request())
            self.assertEqual(Limit.RETRY_ATTEMPTS, len(client.models.calls))

    def test_bad_request_is_permanent(self) -> None:
        extractor, client = self.extractor(genai_errors.APIError(HttpStatus.BAD_REQUEST, {}))
        with self.assertLogs(), self.assertRaises(PermanentIntegrationError):
            extractor.extract(self.request())
        self.assertEqual(1, len(client.models.calls))

    def test_factory_builds_gemini_from_the_registry(self) -> None:
        config = ExtractorConfig(SampleValue.GEMINI_KEY, SampleValue.GEMINI_MODEL, PromptTemplate(), ExtractionAnswerReader())
        self.assertIsInstance(ExtractorFactory().create(ExtractorName.GEMINI, config), GeminiActionItemExtractor)
