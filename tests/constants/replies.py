"""How the sample events should read in a reply."""

from agent.constants.base import ConstantNamespace


class ReplySample(ConstantNamespace):
    """Expected "when" text for the sample times (Sat 5 Dec 16:00-17:00, Sun 6 Dec all day)."""

    TIMED = "Sat 05 Dec, 04:00 PM–05:00 PM"
    ALL_DAY = "Sun 06 Dec (all day)"
