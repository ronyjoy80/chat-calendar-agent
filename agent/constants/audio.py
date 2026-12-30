"""Audio formats of voice notes."""

from types import MappingProxyType

from agent.constants.base import ConstantNamespace


class AudioType(ConstantNamespace):
    """Media types of voice notes and other audio files."""

    OGG = "audio/ogg"
    BY_SUFFIX = MappingProxyType(
        {
            ".oga": OGG,
            ".ogg": OGG,
            ".opus": OGG,
            ".mp3": "audio/mpeg",
            ".m4a": "audio/mp4",
            ".wav": "audio/wav",
        }
    )
