"""Phone number clean-up, so settings and WhatsApp payloads compare the same way."""

from __future__ import annotations

from agent.constants.app import Separator


class PhoneNumber:
    """Reduces a phone number to digits only ("+91 98000 00001" and "919800000001" become equal), as WhatsApp sends it."""

    @staticmethod
    def normalize(raw: str) -> str:
        """Return only the digits of `raw`."""
        return Separator.EMPTY.join(character for character in raw if character.isdigit())

    @classmethod
    def normalize_list(cls, raw: str) -> frozenset[str]:
        """Split a comma-separated list and return the cleaned numbers, skipping blanks."""
        numbers = (cls.normalize(part) for part in raw.split(Separator.LIST))
        return frozenset(number for number in numbers if number)
