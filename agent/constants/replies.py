"""Everything the agent says back to you in the chat: reply texts, button labels and reactions."""

from types import MappingProxyType

from agent.constants.base import ConstantNamespace
from agent.constants.categories import ChangeKind


class ReplyText(ConstantNamespace):
    """Reply messages; templates are filled with str.format."""

    WELCOME = (
        "Hi! Tell me what is coming up, in a message or a voice note, and I will put it in your Google Calendar "
        "after you say yes.\n\n"
        "Try: “Dentist on Friday at 4pm”.\n"
        "Then: “move it to 5pm”, “make it red” or “remove it”."
    )
    UNDO_HINT = "Tap Undo if this is wrong."
    UNDONE = "Removed {} event(s) from your calendar."
    UNDO_NOTHING = "There is nothing to undo for that message."
    UNSUPPORTED = "I can read text messages and voice notes only."
    AUDIO_TOO_LONG = "That voice note is too long for me. Please keep it under about 5 minutes."
    FAILED = "Sorry, I could not process that message. Please send it again a bit later."
    ELLIPSIS = "…"

    # A change waiting for your Yes.
    PROPOSAL_HEADER = "Shall I do this?"
    CLASH_HEADER = "⚠️ Clashes with what is already in your calendar:"
    CLASH_LINE = "• {title} — {when}"
    PROPOSAL_FOOTER = "Tap Yes or No, or type yes or no."
    CHANGE_COLOUR = "colour to {}"
    CHANGE_TIME = "time to {}"
    CHANGE_TITLE = "title to “{}”"

    # After your Yes.
    DONE_HEADER = "Done:"
    GONE_LINE = "❔ {title} is no longer in your calendar, so I left it."

    # A question when the agent is unsure what you mean.
    QUESTION_FOOTER = "Tap an answer, or type your own."

    # Answers that find nothing to act on.
    DECLINED = "OK, I changed nothing."
    NOTHING_WAITING = "There is nothing waiting for your yes or no."
    STALE = "That request is no longer waiting (it was answered or is over a day old). Please send it again if you still need it."
    REPLACED = "That one was replaced by your newer request. Please answer the latest message."
    NO_TARGET = (
        "I couldn't find that event among the ones I added or changed for you in the last 30 days. "
        "I can only change those."
    )
    BUTTON_UNKNOWN = "That button is no longer in use."


class ChangeLine(ConstantNamespace):
    """One line per change: as proposed (waiting for your Yes) and as done; filled with title, when and changes."""

    PROPOSED = MappingProxyType(
        {
            ChangeKind.CREATE: "➕ Add: {title} — {when}",
            ChangeKind.UPDATE: "✏️ Change: {title} — {when}: {changes}",
            ChangeKind.DELETE: "🗑️ Remove: {title} — {when}",
        }
    )
    DONE = MappingProxyType(
        {
            ChangeKind.CREATE: "➕ Added: {title} — {when}",
            ChangeKind.UPDATE: "✏️ Changed: {title} — {when}: {changes}",
            ChangeKind.DELETE: "🗑️ Removed: {title} — {when}",
        }
    )


class ButtonLabel(ConstantNamespace):
    """Labels of reply buttons and of the list button (WhatsApp allows 20 characters)."""

    UNDO = "Undo"
    YES = "Yes"
    NO = "No"
    CHOOSE = "Choose"


class Emoji(ConstantNamespace):
    """Reactions the agent puts on your message (reactions are free on WhatsApp; Telegram has its own stand-ins)."""

    DONE = "✅"
    NO_ACTION = "\U0001f44c"
    FAILED = "⚠️"
