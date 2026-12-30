"""Vocabulary of the one-time Google sign-in tool (tools/calendar_authorizer.py)."""

from agent.constants.base import ConstantNamespace


class OAuthParam(ConstantNamespace):
    """Query and form parameter names of Google's OAuth 2.0 flow."""

    CLIENT_ID = "client_id"
    CLIENT_SECRET = "client_secret"
    REDIRECT_URI = "redirect_uri"
    RESPONSE_TYPE = "response_type"
    SCOPE = "scope"
    ACCESS_TYPE = "access_type"
    PROMPT = "prompt"
    CODE_CHALLENGE = "code_challenge"
    CODE_CHALLENGE_METHOD = "code_challenge_method"
    STATE = "state"
    CODE = "code"
    CODE_VERIFIER = "code_verifier"
    GRANT_TYPE = "grant_type"
    ERROR = "error"
    REFRESH_TOKEN = "refresh_token"


class OAuthValue(ConstantNamespace):
    """Fixed values sent in the OAuth flow."""

    CODE = "code"
    OFFLINE = "offline"
    CONSENT = "consent"
    S256 = "S256"
    AUTHORIZATION_CODE = "authorization_code"
    FORM_CONTENT_TYPE = "application/x-www-form-urlencoded"


class OAuthClientKey(ConstantNamespace):
    """Top-level keys of the OAuth client JSON downloaded from Google Cloud."""

    INSTALLED = "installed"
    WEB = "web"


class Loopback(ConstantNamespace):
    """Local address Google sends you back to after sign-in."""

    HOST = "127.0.0.1"
    ANY_PORT = 0
    REDIRECT_URI = "http://127.0.0.1:{}/"
    QUERY_START = "?"
    PKCE_VERIFIER_BYTES = 48
    STATE_BYTES = 16
    WAIT_SECONDS = 300
    REQUEST_SECONDS = 10


class AuthorizerCli(ConstantNamespace):
    """Command-line arguments of the sign-in tool."""

    CLIENT_FILE = "client_file"
    OUTPUT = "--output"
    DEFAULT_OUTPUT = "secrets/calendar_credentials.json"
    JSON_INDENT = 2


class AuthorizerText(ConstantNamespace):
    """Text the sign-in tool prints or shows in the browser."""

    DESCRIPTION = "Sign in to Google once and save the Calendar credentials for the agent."
    CLIENT_FILE_HELP = "OAuth client JSON (type Desktop app) downloaded from Google Cloud"
    OUTPUT_HELP = "Where to save the credentials JSON (keep it out of git)"
    OPEN_BROWSER = "Opening your browser to sign in to Google. If it does not open, visit:\n{}"
    WAITING = "Waiting for Google to send you back here..."
    BROWSER_DONE = "Calendar access granted. You can close this tab."
    BROWSER_FAILED = "Sign-in did not finish ({}). You can close this tab."
    SAVED = "Saved the calendar credentials to {}. Upload them with deploy/deploy.ps1, then delete the file."
    NO_REFRESH_TOKEN = (
        "Google did not return a refresh token. Remove the app's access at "
        "https://myaccount.google.com/permissions and run the tool again."
    )
    STATE_MISMATCH = "The sign-in answer did not belong to this request."
    NO_ANSWER = "No sign-in answer arrived in time."
    CLIENT_FILE_INVALID = "The client file is not an OAuth client JSON from Google Cloud."
    TOKEN_EXCHANGE_FAILED = "Google refused the sign-in code: {}"
