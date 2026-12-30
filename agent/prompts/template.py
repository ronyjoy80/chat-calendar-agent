"""Loads markdown prompts from this package and fills in their placeholders."""

from __future__ import annotations

from datetime import datetime
from functools import cached_property
from importlib import resources
from string import Template
from zoneinfo import ZoneInfo

from agent.constants.app import Encoding, PackageName, Separator
from agent.constants.categories import ColourWord, TaskCategory
from agent.constants.gemini import PromptField, PromptName
from agent.constants.time import DateFormat, TimeSpec
from agent.domain.models import ConversationState
from agent.prompts.memory_writer import MemoryPromptWriter


class PromptTemplate:
    """Reads a prompt written in markdown and fills in today's date, your time zone, the allowed categories and colours, and what the agent remembers.

    Placeholders use $name (string.Template), so the markdown can hold any other text.
    """

    def __init__(
        self,
        name: str = PromptName.EXTRACT_ACTION_ITEMS,
        package: str = PackageName.PROMPTS,
        memory_writer: MemoryPromptWriter | None = None,
    ) -> None:
        self._name = name
        self._package = package
        self._memory_writer = memory_writer or MemoryPromptWriter()

    @cached_property
    def text(self) -> str:
        """The raw markdown, read once."""
        return resources.files(self._package).joinpath(self._name).read_text(encoding=Encoding.UTF8)

    def render(self, now: datetime, zone: ZoneInfo, memory: ConversationState | None = None) -> str:
        """Return the prompt for a message received at `now` in `zone`, with what the agent remembers of this sender."""
        return Template(self.text).substitute(
            {
                PromptField.NOW: now.strftime(DateFormat.PROMPT_NOW),
                PromptField.ISO_NOW: now.isoformat(timespec=TimeSpec.MINUTES),
                PromptField.TIME_ZONE: zone.key,
                PromptField.CATEGORIES: Separator.LIST_JOIN.join(category.value for category in TaskCategory),
                PromptField.COLOURS: Separator.LIST_JOIN.join(colour.value for colour in ColourWord),
                PromptField.MEMORY: self._memory_writer.write(memory or ConversationState()),
            }
        )
