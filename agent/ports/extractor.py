"""Port: the understanding engine that finds action items in a message, plus its registry and factory."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from agent.core.registry import Registry
from agent.domain.change_requests import ExtractionAnswerReader
from agent.domain.models import ExtractionRequest, ExtractionResult
from agent.prompts.template import PromptTemplate


@dataclass(frozen=True, slots=True)
class ExtractorConfig:
    """What any understanding engine is built from."""

    api_key: str
    model: str
    prompt: PromptTemplate
    answers: ExtractionAnswerReader


class ActionItemExtractor(ABC):
    """Reads one WhatsApp message (text or voice note), with what the agent remembers, and returns what it asks for."""

    @classmethod
    @abstractmethod
    def from_config(cls, config: ExtractorConfig) -> ActionItemExtractor:
        """Build the engine from its config."""

    @abstractmethod
    def extract(self, request: ExtractionRequest) -> ExtractionResult:
        """Return the requests (and transcript, for voice notes) in the message, or a question when it is unclear."""


class ExtractorRegistry(Registry):
    """Understanding engines by name; an engine joins with @ExtractorRegistry.register(name)."""

    entry_type = ActionItemExtractor


class ExtractorFactory:
    """Creates the understanding engine named in settings (EXTRACTOR=gemini), so another engine can be added without touching the pipeline."""

    def __init__(self, registry: type[ExtractorRegistry] = ExtractorRegistry) -> None:
        self._registry = registry

    def create(self, name: str, config: ExtractorConfig) -> ActionItemExtractor:
        """Return a ready engine registered under `name`."""
        engine_class: type[ActionItemExtractor] = self._registry.resolve(name)
        return engine_class.from_config(config)
