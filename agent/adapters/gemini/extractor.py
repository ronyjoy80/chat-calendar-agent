"""Gemini implementation of the ActionItemExtractor port (registered as "gemini")."""

from __future__ import annotations

import json
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from agent.adapters.gemini.schema import ExtractionSchema
from agent.constants.app import ExtractorName
from agent.constants.errors import ErrorMessage
from agent.constants.gemini import GeminiText, MimeType
from agent.constants.http import HttpStatus
from agent.constants.limits import Limit
from agent.constants.logs import LogStageName
from agent.core.decorators import LogStage, RetryOnTransient
from agent.core.errors import AgentError, ExtractionError, PermanentIntegrationError, TransientIntegrationError
from agent.domain.change_requests import ExtractionAnswerReader
from agent.domain.models import ExtractionRequest, ExtractionResult
from agent.ports.extractor import ActionItemExtractor, ExtractorConfig, ExtractorRegistry
from agent.prompts.template import PromptTemplate


@ExtractorRegistry.register(ExtractorName.GEMINI)
class GeminiActionItemExtractor(ActionItemExtractor):
    """Asks Gemini to read a text or voice message, with what the agent remembers, and answer as JSON in a fixed shape.

    Voice notes go to Gemini as audio, so transcription and understanding happen in one
    call. Temperature 0 keeps answers stable when Cloud Tasks retries a message.
    """

    def __init__(
        self,
        client: Any,
        model: str,
        prompt: PromptTemplate,
        answers: ExtractionAnswerReader,
        schema: types.Schema,
    ) -> None:
        self._client = client
        self._model = model
        self._prompt = prompt
        self._answers = answers
        self._schema = schema

    @classmethod
    def from_config(cls, config: ExtractorConfig) -> GeminiActionItemExtractor:
        client = genai.Client(
            api_key=config.api_key,
            http_options=types.HttpOptions(timeout=Limit.GEMINI_TIMEOUT_MS),
        )
        return cls(client, config.model, config.prompt, config.answers, ExtractionSchema().build())

    @LogStage(LogStageName.EXTRACT)
    @RetryOnTransient()
    def extract(self, request: ExtractionRequest) -> ExtractionResult:
        config = types.GenerateContentConfig(
            system_instruction=self._prompt.render(request.now, request.zone, request.memory),
            response_mime_type=MimeType.JSON,
            response_schema=self._schema,
            temperature=Limit.GEMINI_TEMPERATURE,
        )
        try:
            response = self._client.models.generate_content(
                model=self._model,
                contents=self._contents(request),
                config=config,
            )
        except genai_errors.APIError as error:
            raise self._api_error(error) from error
        return self._parse(response.text, request)

    def _contents(self, request: ExtractionRequest) -> list[Any]:
        parts: list[Any] = []
        if request.audio is not None:
            parts.append(types.Part.from_bytes(data=request.audio.data, mime_type=request.audio.mime_type))
            parts.append(GeminiText.AUDIO_MESSAGE)
        if request.text:
            parts.append(GeminiText.TEXT_MESSAGE.format(request.text[: Limit.MAX_TEXT_CHARS]))
        return parts

    def _parse(self, text: str | None, request: ExtractionRequest) -> ExtractionResult:
        if not text:
            raise ExtractionError(ErrorMessage.EXTRACTION_EMPTY)
        try:
            answer = json.loads(text)
        except json.JSONDecodeError as error:
            raise ExtractionError(ErrorMessage.EXTRACTION_INVALID.format(error)) from error
        if not isinstance(answer, dict):
            raise ExtractionError(ErrorMessage.EXTRACTION_INVALID.format(type(answer).__name__))
        return self._answers.read(answer, request.zone)

    def _api_error(self, error: genai_errors.APIError) -> AgentError:
        # 429 covers both per-minute limits and the free tier's daily cap; Cloud Tasks backs off and retries.
        message = ErrorMessage.GEMINI_ERROR.format(error.code, error.message)
        code = error.code or HttpStatus.INTERNAL_ERROR
        if code in HttpStatus.RETRYABLE_CLIENT_ERRORS or code >= HttpStatus.SERVER_ERROR_FLOOR:
            return TransientIntegrationError(message)
        return PermanentIntegrationError(message)
