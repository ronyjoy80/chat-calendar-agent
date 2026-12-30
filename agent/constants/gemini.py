"""Gemini vocabulary: the answer's JSON fields, prompt placeholders and media types."""

from agent.constants.base import ConstantNamespace


class ExtractionField(ConstantNamespace):
    """Field names of the JSON answer the model must give (see ExtractionSchema)."""

    TRANSCRIPT = "transcript"
    ITEMS = "items"
    INTENT = "intent"
    TITLE = "title"
    CATEGORY = "category"
    URGENT = "urgent"
    START = "start"
    END = "end"
    DATE = "date"
    LOCATION = "location"
    NOTES = "notes"
    CONFIDENCE = "confidence"
    TARGET = "target"
    COLOUR = "colour"
    QUESTION = "question"
    OPTIONS = "options"


class PromptName(ConstantNamespace):
    """File names of the markdown prompts in agent/prompts."""

    EXTRACT_ACTION_ITEMS = "extract_action_items.md"


class PromptField(ConstantNamespace):
    """Placeholders ($name) filled into the prompts."""

    NOW = "now"
    ISO_NOW = "iso_now"
    TIME_ZONE = "time_zone"
    CATEGORIES = "categories"
    COLOURS = "colours"
    MEMORY = "memory"


class GeminiText(ConstantNamespace):
    """Text sent to the model next to the user's message."""

    TEXT_MESSAGE = "WhatsApp message:\n{}"
    AUDIO_MESSAGE = "The WhatsApp message is the attached voice note."


class MemoryPromptText(ConstantNamespace):
    """The "What you remember" part of the prompt: remembered events and what waits for an answer."""

    LABEL = "E{}"
    EVENTS_HEADER = "Events you added or changed for this person, the most recently added or changed first:"
    EVENT_LINE = "- {label}: {title} — {when} — colour {colour}"
    NO_EVENTS = "- none yet"
    PROPOSAL_HEADER = "Waiting for yes or no, the change you proposed:"
    QUESTION_HEADER = "Waiting for the answer to your question:"
    WAITING_LINE = "- {}"
    OPTION_LINE = "  {}. {}"
    NOTHING_WAITING = "Nothing is waiting for an answer."
    DEFAULT_COLOUR = "default"


class MimeType(ConstantNamespace):
    """Media types of model answers and audio."""

    JSON = "application/json"
    OGG = "audio/ogg"
