"""The source of "now", kept behind a class so tests can fix the time."""

from __future__ import annotations

from datetime import datetime, tzinfo


class Clock:
    """Tells the current time in a given zone; "tomorrow at 3" is worked out from this."""

    def now(self, zone: tzinfo) -> datetime:
        """Return the current zone-aware time."""
        return datetime.now(zone)
