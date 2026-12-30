"""Values for the sign-in tool tests (fake OAuth client, fake Google answers)."""

from agent.constants.base import ConstantNamespace


class AuthorizerSample(ConstantNamespace):
    """A fake OAuth client file, sign-in code and token answers."""

    CLIENT_ID = "id-1.apps.googleusercontent.com"
    CLIENT_SECRET = "secret-1"
    INSTALLED_JSON = '{"installed": {"client_id": "id-1.apps.googleusercontent.com", "client_secret": "secret-1"}}'
    WEB_JSON = '{"web": {"client_id": "id-1.apps.googleusercontent.com", "client_secret": "secret-1"}}'
    NO_SECRET_JSON = '{"installed": {"client_id": "id-1.apps.googleusercontent.com"}}'
    LIST_JSON = "[]"
    NOT_JSON = "client_secret"
    CLIENT_FILE = "client_secret.json"
    OUTPUT_FILE = "calendar_credentials.json"
    MISSING_FILE = "missing.json"
    CODE = "4/sign-in-code"
    REFRESH_TOKEN = "1//refresh-token"
    TOKEN_ANSWER = b'{"access_token": "ya29.token", "refresh_token": "1//refresh-token", "expires_in": 3599}'
    TOKEN_ANSWER_WITHOUT_REFRESH = b'{"access_token": "ya29.token", "expires_in": 3599}'
    TOKEN_ERROR = b'{"error": "invalid_grant"}'
    LIST_ANSWER = b"[]"
    WRONG_STATE = "not-the-state"
    ACCESS_DENIED = "access_denied"
    FAVICON = "favicon.ico"
    QUERY_START = "?"
    VERIFIER = "verifier-1"
    REDIRECT_URI = "http://127.0.0.1:1/"
    HTTP_REASON = "Bad Request"


class LocalChatSample(ConstantNamespace):
    """Typed lines and files for the local chat tests."""

    VOICE_FILE = "note.ogg"
    TEXT_FILE = "note.txt"
    MISSING_VOICE = "missing.ogg"
    VOICE_LINE = "/voice {}"
    UNKNOWN_COMMAND = "/bogus"
    NOT_LISTED = "7"
    FIRST = "1"
    SECOND = "2"
    LOG_LEVEL = "ERROR"
