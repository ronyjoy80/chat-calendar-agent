"""Values for the adapter tests: web API answers, Google errors and model answers."""

from types import MappingProxyType

from agent.constants.base import ConstantNamespace


class HttpSample(ConstantNamespace):
    """Addresses, answers and failures of a chat app's web API."""

    SERVICE = "Sample API"
    URL = "https://api.example.test/secret-part/messages"
    SECRET_PART = "secret-part"
    PLAIN_HTTP_URL = "http://api.example.test/file"
    HEADERS = MappingProxyType({"X-Sample": "sample-value"})
    HEADER = "X-sample"
    HEADER_VALUE = "sample-value"
    FIELD = "field"
    OK_JSON = b'{"field": "ok"}'
    LIST_JSON = b"[1, 2]"
    NOT_JSON = b"<html>"
    ERROR_REASON = "error"
    ERROR_DETAIL = b'{"error": {"message": "Invalid parameter"}}'
    NETWORK_DOWN = "network is down"
    LONG_REPLY_CHARACTER = "x"


class GraphSample(ConstantNamespace):
    """Meta Graph API paths and answers."""

    PATH = "100000000000001/messages"
    URL = "https://graph.facebook.com/v99.0/100000000000001/messages"
    MEDIA_URL = "https://lookaside.fbsbx.example/whatsapp_business/attachments/?mid=1"
    OK_JSON = b'{"messages": [{"id": "wamid.OUT000001"}]}'
    BEARER = "Bearer test-access-token"


class GoogleSample(ConstantNamespace):
    """Messages put into Google client-library errors."""

    REASON = "simulated Google error"
    COLLECTION = "messages"
    EVENT_ID = "abc123"
    HTTP_STATUS_KEY = "status"
    CALENDAR_ID_ARG = "calendarId"
    EVENT_ID_ARG = "eventId"
    BODY_ARG = "body"
    TIME_MIN_ARG = "timeMin"
    TIME_MAX_ARG = "timeMax"
    BUSY_START_UTC = "2026-12-05T11:00:00Z"
    BUSY_END_UTC = "2026-12-05T12:00:00Z"
    ALL_DAY = "2026-12-05"
    NOT_A_TIME = "soon"


class ModelSample(ConstantNamespace):
    """Answers the model might give."""

    ITEMS_JSON = (
        '{"transcript": "  Pay the electricity bill on Saturday  ", "items": ['
        '{"intent": "create", "title": "Pay electricity bill", "category": "finance", "urgent": false,'
        ' "start": null, "end": null, "date": "2026-12-05", "location": null, "notes": null, "confidence": 0.9},'
        '{"intent": "none", "title": "Chit-chat", "category": "personal", "urgent": false, "confidence": 0.2}'
        "]}"
    )
    NO_ITEMS_JSON = '{"transcript": null, "items": []}'
    QUESTION_JSON = (
        '{"transcript": null, "items": [{"intent": "update", "target": "E1", "colour": "red", "category": "work",'
        ' "urgent": false, "confidence": 0.4}], "question": "Which meeting should I make red?",'
        ' "options": ["Dentist, Sat 5 Dec", "  ", "Team call, Sat 5 Dec"]}'
    )
    LIST_JSON = "[]"
    NOT_JSON = "Sure! Here are your items:"
    EMPTY = ""
    BILL_TITLE = "Pay electricity bill"


class ExtractorCall(ConstantNamespace):
    """Keyword arguments of the generate_content call the tests inspect."""

    MODEL = "model"
    CONTENTS = "contents"
    CONFIG = "config"
