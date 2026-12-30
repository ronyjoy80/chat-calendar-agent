"""Names used in Firestore (the message ledger and the conversations) and in Cloud Task bodies."""

from agent.constants.base import ConstantNamespace


class FirestoreCollection(ConstantNamespace):
    """Firestore collection names."""

    MESSAGES = "messages"
    CONVERSATIONS = "conversations"


class LedgerField(ConstantNamespace):
    """Field names of one ledger document (one per WhatsApp message)."""

    MESSAGE_ID = "message_id"
    SENDER = "sender"
    KIND = "kind"
    STATUS = "status"
    RECEIVED_AT = "received_at"
    UPDATED_AT = "updated_at"
    EXPIRES_AT = "expires_at"
    EVENT_IDS = "event_ids"


class TaskField(ConstantNamespace):
    """Field names of the JSON body a Cloud Task carries to the worker."""

    MESSAGE_ID = "message_id"
    SENDER = "sender"
    KIND = "kind"
    RECEIVED_AT = "received_at"
    TEXT = "text"
    MEDIA_ID = "media_id"
    MEDIA_MIME = "media_mime"
    BUTTON_ID = "button_id"
    FORWARDED = "forwarded"


class ConversationField(ConstantNamespace):
    """Field names of one conversation document (one per sender): memory, the waiting change or question, and what they hold."""

    # The document.
    MEMORY = "memory"
    PENDING = "pending"
    UPDATED_AT = "updated_at"
    EXPIRES_AT = "expires_at"
    # A remembered event.
    EVENT_ID = "event_id"
    TITLE = "title"
    COLOUR_ID = "colour_id"
    TIMING = "timing"
    TOUCHED_AT = "touched_at"
    # A time.
    START = "start"
    END = "end"
    DAY = "day"
    NEEDS_DATE = "needs_date"
    # The waiting change or question.
    MESSAGE_ID = "message_id"
    CHANGES = "changes"
    QUESTION = "question"
    OPTIONS = "options"
    # One proposed change.
    KIND = "kind"
    DRAFT = "draft"
    TARGET = "target"
    PATCH = "patch"
    # The event to add.
    SUMMARY = "summary"
    DESCRIPTION = "description"
    LOCATION = "location"
    TIME_ZONE = "time_zone"
    SOURCE_MESSAGE_ID = "source_message_id"
