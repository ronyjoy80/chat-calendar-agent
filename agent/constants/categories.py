"""String-valued enums for message kinds, intents and task categories."""

from enum import StrEnum


class MessageKind(StrEnum):
    """Kinds of message the agent tells apart; each has its own handler class."""

    TEXT = "text"
    AUDIO = "audio"
    BUTTON_REPLY = "button_reply"
    WELCOME = "welcome"
    UNSUPPORTED = "unsupported"


class Intent(StrEnum):
    """What the model says one part of a message asks for: a new event, a change, a removal, a yes or no, or nothing."""

    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    CONFIRM = "confirm"
    DECLINE = "decline"
    NONE = "none"


class ChangeKind(StrEnum):
    """What one proposed change does to the calendar."""

    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"


class ColourWord(StrEnum):
    """Colour names you may ask for; each maps to one Google Calendar colour (see ColourWordMap)."""

    RED = "red"
    PINK = "pink"
    ORANGE = "orange"
    YELLOW = "yellow"
    GREEN = "green"
    LIGHT_GREEN = "light green"
    BLUE = "blue"
    LIGHT_BLUE = "light blue"
    PURPLE = "purple"
    LAVENDER = "lavender"
    GREY = "grey"


class ButtonAction(StrEnum):
    """What a tapped button asks for; the first part of its id (see ButtonId)."""

    YES = "yes"
    NO = "no"
    UNDO = "undo"
    PICK = "pick"


class TaskCategory(StrEnum):
    """Kinds of action item; each maps to one calendar colour."""

    WORK = "work"
    DEADLINE = "deadline"
    HEALTH = "health"
    FINANCE = "finance"
    FAMILY = "family"
    TRAVEL = "travel"
    ERRAND = "errand"
    LEARNING = "learning"
    PERSONAL = "personal"


class LedgerStatus(StrEnum):
    """Where a message stands in the ledger."""

    QUEUED = "queued"
    DONE = "done"
    UNDONE = "undone"
    FAILED = "failed"
