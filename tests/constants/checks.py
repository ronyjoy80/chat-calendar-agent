"""Shapes and patterns the tests check results against."""

from agent.constants.base import ConstantNamespace


class EventIdShape(ConstantNamespace):
    """Google Calendar event ids: base32hex characters (0-9, a-v), 5 to 1024 long; ours are 52."""

    PATTERN = r"^[0-9a-v]+$"
    LENGTH = 52


class PatchTarget(ConstantNamespace):
    """Attribute names the tests replace, and paths the fake clients build."""

    SLEEP = "sleep"
    QUEUE_PATH = "projects/{}/locations/{}/queues/{}"
