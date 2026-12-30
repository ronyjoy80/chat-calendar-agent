"""WhatsApp Cloud API vocabulary: webhook fields, message types, Graph API paths and button ids."""

from agent.constants.base import ConstantNamespace


class WhatsAppField(ConstantNamespace):
    """JSON field names in Meta's webhook payloads and in the messages the agent sends."""

    OBJECT = "object"
    ENTRY = "entry"
    CHANGES = "changes"
    FIELD = "field"
    VALUE = "value"
    MESSAGES = "messages"
    STATUSES = "statuses"
    FROM = "from"
    ID = "id"
    TIMESTAMP = "timestamp"
    TYPE = "type"
    TEXT = "text"
    BODY = "body"
    AUDIO = "audio"
    MIME_TYPE = "mime_type"
    INTERACTIVE = "interactive"
    BUTTON_REPLY = "button_reply"
    CONTEXT = "context"
    FORWARDED = "forwarded"
    FREQUENTLY_FORWARDED = "frequently_forwarded"
    MESSAGING_PRODUCT = "messaging_product"
    RECIPIENT_TYPE = "recipient_type"
    TO = "to"
    PREVIEW_URL = "preview_url"
    REACTION = "reaction"
    MESSAGE_ID = "message_id"
    EMOJI = "emoji"
    STATUS = "status"
    ACTION = "action"
    BUTTONS = "buttons"
    REPLY = "reply"
    TITLE = "title"
    URL = "url"
    FILE_SIZE = "file_size"
    LIST_REPLY = "list_reply"
    SECTIONS = "sections"
    ROWS = "rows"
    BUTTON = "button"
    DESCRIPTION = "description"
    ERRORS = "errors"
    CODE = "code"
    ERROR_DATA = "error_data"
    DETAILS = "details"


class WhatsAppValue(ConstantNamespace):
    """Fixed values that appear in WhatsApp payloads."""

    OBJECT_WABA = "whatsapp_business_account"
    PRODUCT = "whatsapp"
    RECIPIENT_INDIVIDUAL = "individual"
    STATUS_READ = "read"
    STATUS_FAILED = "failed"
    INTERACTIVE_BUTTON = "button"
    INTERACTIVE_LIST = "list"
    BUTTON_TYPE_REPLY = "reply"


class WhatsAppMessageType(ConstantNamespace):
    """Values of a message's `type` field."""

    TEXT = "text"
    AUDIO = "audio"
    INTERACTIVE = "interactive"
    REACTION = "reaction"


class GraphApi(ConstantNamespace):
    """Meta Graph API address templates."""

    BASE_URL = "https://graph.facebook.com/{version}/{path}"
    MESSAGES_PATH = "{phone_number_id}/messages"
    MEDIA_PATH = "{media_id}"


class WebhookParam(ConstantNamespace):
    """Query parameters of Meta's one-time webhook subscription check."""

    MODE = "hub.mode"
    VERIFY_TOKEN = "hub.verify_token"
    CHALLENGE = "hub.challenge"
    SUBSCRIBE = "subscribe"


class SignatureFormat(ConstantNamespace):
    """Shape of the X-Hub-Signature-256 header."""

    PREFIX = "sha256="


class ButtonId(ConstantNamespace):
    """Ids carried by reply buttons and list rows: "<action>:<message id>", so a tap can be traced back to its message.

    The action word must be a ButtonAction value; a pick also carries the option's number.
    """

    SEPARATOR = ":"
    UNDO = "undo:{}"
    YES = "yes:{}"
    NO = "no:{}"
    PICK = "pick:{}:{}"
