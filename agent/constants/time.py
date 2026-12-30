"""Date and time formats used in replies, prompts and stored records."""

from agent.constants.base import ConstantNamespace


class DateFormat(ConstantNamespace):
    """strftime patterns."""

    DAY = "%a %d %b"
    TIME = "%I:%M %p"
    PROMPT_NOW = "%A %d %B %Y, %H:%M"


class TimeSpec(ConstantNamespace):
    """isoformat precision values."""

    MINUTES = "minutes"


class WhenText(ConstantNamespace):
    """How an event's time is described in a reply."""

    TIMED = "{day}, {start}–{end}"
    ALL_DAY = "{day} (all day)"
    NEEDS_DATE = "today (no date given)"
