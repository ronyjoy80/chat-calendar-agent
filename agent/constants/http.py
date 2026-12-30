"""HTTP vocabulary: methods, headers, content types, status codes and response bodies."""

from agent.constants.base import ConstantNamespace


class HttpMethod(ConstantNamespace):
    """HTTP methods the agent sends or accepts."""

    GET = "GET"
    POST = "POST"


class HttpHeader(ConstantNamespace):
    """HTTP header names read or written by the agent."""

    CONTENT_TYPE = "Content-Type"
    AUTHORIZATION = "Authorization"
    HUB_SIGNATURE = "X-Hub-Signature-256"
    TELEGRAM_SECRET = "X-Telegram-Bot-Api-Secret-Token"
    TASK_RETRY_COUNT = "X-CloudTasks-TaskRetryCount"


class ServiceName(ConstantNamespace):
    """What error messages call the web APIs of the chat apps."""

    WHATSAPP = "WhatsApp Graph API"
    TELEGRAM = "Telegram Bot API"


class AuthScheme(ConstantNamespace):
    """Templates for the Authorization header."""

    BEARER = "Bearer {}"


class ContentType(ConstantNamespace):
    """Content types of request and response bodies."""

    JSON = "application/json"
    TEXT = "text/plain; charset=utf-8"


class UrlScheme(ConstantNamespace):
    """URL schemes the agent accepts for downloads."""

    HTTPS = "https"


class HttpStatus(ConstantNamespace):
    """HTTP status codes the agent returns or reacts to."""

    OK = 200
    BAD_REQUEST = 400
    FORBIDDEN = 403
    NOT_FOUND = 404
    METHOD_NOT_ALLOWED = 405
    REQUEST_TIMEOUT = 408
    CONFLICT = 409
    GONE = 410
    TOO_MANY_REQUESTS = 429
    INTERNAL_ERROR = 500
    SERVICE_UNAVAILABLE = 503
    SERVER_ERROR_FLOOR = 500
    RETRYABLE_CLIENT_ERRORS = frozenset({REQUEST_TIMEOUT, TOO_MANY_REQUESTS})
    # An event id that already exists (a retried insert), and an event that is no longer there.
    ALREADY_THERE = frozenset({CONFLICT})
    ALREADY_GONE = frozenset({NOT_FOUND, GONE})


class ResponseBody(ConstantNamespace):
    """Short plain-text bodies the agent's endpoints answer with."""

    OK = "ok"
    REJECTED = "rejected"
    RETRY = "retry later"
    FAILED = "failed"
    DROPPED = "dropped"
    NOT_ALLOWED = "method not allowed"
