"""The JSON shape Gemini must answer in."""

from __future__ import annotations

from google.genai import types

from agent.constants.categories import ColourWord, Intent, TaskCategory
from agent.constants.gemini import ExtractionField


class ExtractionSchema:
    """Builds the structured-output schema: an optional transcript, a list of requests with fixed fields, and an optional question.

    Gemini's structured output keeps the answer to this shape, so the agent never has to
    guess at free text.
    """

    def build(self) -> types.Schema:
        """Return the schema for the whole answer."""
        order = [ExtractionField.TRANSCRIPT, ExtractionField.ITEMS, ExtractionField.QUESTION, ExtractionField.OPTIONS]
        return types.Schema(
            type=types.Type.OBJECT,
            properties={
                ExtractionField.TRANSCRIPT: self._text(nullable=True),
                ExtractionField.ITEMS: types.Schema(type=types.Type.ARRAY, items=self._item()),
                ExtractionField.QUESTION: self._text(nullable=True),
                ExtractionField.OPTIONS: types.Schema(type=types.Type.ARRAY, items=self._text()),
            },
            required=[ExtractionField.ITEMS],
            property_ordering=order,
        )

    def _item(self) -> types.Schema:
        order = [
            ExtractionField.INTENT,
            ExtractionField.TARGET,
            ExtractionField.TITLE,
            ExtractionField.CATEGORY,
            ExtractionField.URGENT,
            ExtractionField.START,
            ExtractionField.END,
            ExtractionField.DATE,
            ExtractionField.COLOUR,
            ExtractionField.LOCATION,
            ExtractionField.NOTES,
            ExtractionField.CONFIDENCE,
        ]
        return types.Schema(
            type=types.Type.OBJECT,
            properties={
                ExtractionField.INTENT: self._choice([intent.value for intent in Intent]),
                ExtractionField.TARGET: self._text(nullable=True),
                ExtractionField.TITLE: self._text(nullable=True),
                ExtractionField.CATEGORY: self._choice([category.value for category in TaskCategory]),
                ExtractionField.URGENT: types.Schema(type=types.Type.BOOLEAN),
                ExtractionField.START: self._text(nullable=True),
                ExtractionField.END: self._text(nullable=True),
                ExtractionField.DATE: self._text(nullable=True),
                ExtractionField.COLOUR: self._choice([colour.value for colour in ColourWord], nullable=True),
                ExtractionField.LOCATION: self._text(nullable=True),
                ExtractionField.NOTES: self._text(nullable=True),
                ExtractionField.CONFIDENCE: types.Schema(type=types.Type.NUMBER),
            },
            required=[
                ExtractionField.INTENT,
                ExtractionField.CATEGORY,
                ExtractionField.URGENT,
                ExtractionField.CONFIDENCE,
            ],
            property_ordering=order,
        )

    def _text(self, nullable: bool = False) -> types.Schema:
        return types.Schema(type=types.Type.STRING, nullable=nullable)

    def _choice(self, values: list[str], nullable: bool = False) -> types.Schema:
        return types.Schema(type=types.Type.STRING, enum=values, nullable=nullable)
