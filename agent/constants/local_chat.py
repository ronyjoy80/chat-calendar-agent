"""Vocabulary of the local chat tool (tools/local_chat.py): the terminal stands in for WhatsApp."""

from types import MappingProxyType

from agent.constants.base import ConstantNamespace


class LocalChatText(ConstantNamespace):
    """What the local chat prints."""

    DESCRIPTION = "Chat with the calendar agent in this terminal: real Gemini and your real Google Calendar, no WhatsApp."
    SECRETS_HELP = "folder holding gemini_api_key.txt and calendar_credentials.json (default: secrets)"
    WELCOME = (
        "Local chat with the calendar agent. Gemini and your Google Calendar are real; this terminal is WhatsApp.\n"
        "Nothing is written to the calendar until you answer yes.\n"
        "Type a message. When answers are listed under a reply, type a number to tap one.\n"
        "  /voice <file>  send a voice note (.ogg, .opus, .mp3, .m4a or .wav, up to 1 MB)\n"
        "  /memory        show what the agent remembers and what waits for your answer\n"
        "  /quit          leave (memory lasts only while the chat runs)"
    )
    PROMPT = "you> "
    REPLY = "agent> {}"
    BUTTON = "   [{}] {}"
    REACTION = "agent reacted {} to your message"
    MISSING_FILE = "Missing {}. Run deploy/save-secrets.ps1 and the calendar sign-in first (see docs/SETUP.md)."
    NO_FILE = "No such file: {}"
    NO_VOICE_FILE = "Give the voice note's file after /voice."
    UNKNOWN_AUDIO = "Use a .ogg, .opus, .mp3, .m4a or .wav file."
    UNKNOWN_MEDIA = "Unknown voice note: {}"
    UNKNOWN_COMMAND = "Unknown command. Use /voice <file>, /memory or /quit."


class LocalChatCommandWord(ConstantNamespace):
    """Commands typed in the local chat."""

    PREFIX = "/"
    QUIT = "/quit"
    MEMORY = "/memory"
    VOICE = "/voice"
    QUOTES = "\"'"


class LocalChatValue(ConstantNamespace):
    """Fixed values of the local chat."""

    SENDER = "local-terminal"
    MESSAGE_ID = "local.{}"
    MEDIA_ID = "local-media-{}"
    LOG_LEVEL = "WARNING"
    SECRETS_DIR = "secrets"
    GEMINI_KEY_FILE = "gemini_api_key.txt"
    CALENDAR_FILE = "calendar_credentials.json"
    AUDIO_MIME = MappingProxyType(
        {
            ".ogg": "audio/ogg",
            ".opus": "audio/ogg",
            ".mp3": "audio/mpeg",
            ".m4a": "audio/mp4",
            ".wav": "audio/wav",
        }
    )


class LocalChatCli(ConstantNamespace):
    """Command-line arguments of the local chat."""

    SECRETS = "--secrets"
