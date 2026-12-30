"""One-time Google sign-in that saves the Calendar credentials the agent runs with.

Run from the project root:  python -m tools.calendar_authorizer path\\to\\client_secret.json
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import secrets
import sys
import time
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import OpenerDirector, Request, build_opener

from agent.constants.app import Encoding, ModuleName
from agent.constants.calendar import CalendarApi, CredentialField, EventIdFormat
from agent.constants.http import ContentType, HttpHeader, HttpMethod, HttpStatus
from agent.constants.limits import Limit
from agent.constants.oauth import (
    AuthorizerCli,
    AuthorizerText,
    Loopback,
    OAuthClientKey,
    OAuthParam,
    OAuthValue,
)


class AuthorizerError(Exception):
    """The sign-in could not be completed; the message says what to do."""


@dataclass(frozen=True, slots=True)
class OAuthClient:
    """The OAuth client (Desktop app type) you created in Google Cloud."""

    client_id: str
    client_secret: str


class OAuthClientFile:
    """Reads the OAuth client JSON downloaded from Google Cloud > APIs & Services > Credentials."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> OAuthClient:
        """Return the client id and secret, or raise AuthorizerError."""
        try:
            data = json.loads(self._path.read_text(encoding=Encoding.UTF8))
        except (OSError, json.JSONDecodeError) as error:
            raise AuthorizerError(AuthorizerText.CLIENT_FILE_INVALID) from error
        section = (data.get(OAuthClientKey.INSTALLED) or data.get(OAuthClientKey.WEB)) if isinstance(data, dict) else None
        if not isinstance(section, dict):
            raise AuthorizerError(AuthorizerText.CLIENT_FILE_INVALID)
        client_id = section.get(OAuthParam.CLIENT_ID)
        client_secret = section.get(OAuthParam.CLIENT_SECRET)
        if not isinstance(client_id, str) or not isinstance(client_secret, str):
            raise AuthorizerError(AuthorizerText.CLIENT_FILE_INVALID)
        return OAuthClient(client_id=client_id, client_secret=client_secret)


class PkcePair:
    """A PKCE verifier and its S256 challenge, so an intercepted sign-in code is useless to anyone else."""

    def __init__(self) -> None:
        self.verifier = secrets.token_urlsafe(Loopback.PKCE_VERIFIER_BYTES)
        digest = hashlib.sha256(self.verifier.encode(Encoding.ASCII)).digest()
        self.challenge = base64.urlsafe_b64encode(digest).decode(Encoding.ASCII).rstrip(EventIdFormat.PADDING)


class LoopbackServer(HTTPServer):
    """A small web server on 127.0.0.1 that keeps the query Google redirects with."""

    answer: dict[str, str] | None = None


class CallbackHandler(BaseHTTPRequestHandler):
    """Takes Google's redirect after sign-in, stores its query, and shows a short note in the browser."""

    server: LoopbackServer
    # A browser may open a connection and send nothing; give up on such a connection after a few seconds.
    timeout = Loopback.REQUEST_SECONDS

    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query)
        answer = {name: values[0] for name, values in query.items() if values}
        # Only Google's redirect carries `state`; other requests (such as /favicon.ico) are not the answer.
        if OAuthParam.STATE in answer:
            self.server.answer = answer
        error = answer.get(OAuthParam.ERROR)
        note = AuthorizerText.BROWSER_FAILED.format(error) if error else AuthorizerText.BROWSER_DONE
        body = note.encode(Encoding.UTF8)
        self.send_response(HttpStatus.OK)
        self.send_header(HttpHeader.CONTENT_TYPE, ContentType.TEXT)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        # The default handler prints every request to stderr; the tool prints its own messages.
        return


class LoopbackReceiver:
    """Waits (up to 5 minutes) for Google to send the browser back with the sign-in code."""

    def __init__(self, wait_seconds: float = Loopback.WAIT_SECONDS) -> None:
        self._server = LoopbackServer((Loopback.HOST, Loopback.ANY_PORT), CallbackHandler)
        self._wait_seconds = wait_seconds

    @property
    def redirect_uri(self) -> str:
        """The address Google must redirect to (a free local port)."""
        return Loopback.REDIRECT_URI.format(self._server.server_port)

    def wait(self) -> dict[str, str]:
        """Handle requests until Google's redirect arrives (or time runs out) and return its query."""
        deadline = time.monotonic() + self._wait_seconds
        try:
            while self._server.answer is None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                self._server.timeout = remaining
                self._server.handle_request()
        finally:
            self._server.server_close()
        if self._server.answer is None:
            raise AuthorizerError(AuthorizerText.NO_ANSWER)
        return self._server.answer


class TokenExchange:
    """Swaps the one-time sign-in code for tokens at Google's token endpoint."""

    def __init__(self, opener: OpenerDirector | None = None) -> None:
        self._opener = opener or build_opener()

    def exchange(self, client: OAuthClient, code: str, verifier: str, redirect_uri: str) -> dict[str, Any]:
        """Return Google's token answer (it holds the refresh token)."""
        form = urlencode(
            {
                OAuthParam.CLIENT_ID: client.client_id,
                OAuthParam.CLIENT_SECRET: client.client_secret,
                OAuthParam.CODE: code,
                OAuthParam.CODE_VERIFIER: verifier,
                OAuthParam.GRANT_TYPE: OAuthValue.AUTHORIZATION_CODE,
                OAuthParam.REDIRECT_URI: redirect_uri,
            }
        ).encode(Encoding.UTF8)
        request = Request(
            CalendarApi.TOKEN_URI,
            data=form,
            method=HttpMethod.POST,
            headers={HttpHeader.CONTENT_TYPE: OAuthValue.FORM_CONTENT_TYPE},
        )
        try:
            with self._opener.open(request, timeout=Limit.HTTP_TIMEOUT_SECONDS) as response:
                answer = json.loads(response.read().decode(Encoding.UTF8))
        except HTTPError as error:
            detail = error.read().decode(Encoding.UTF8, errors=Encoding.ERRORS_REPLACE)
            raise AuthorizerError(AuthorizerText.TOKEN_EXCHANGE_FAILED.format(detail)) from error
        except (URLError, TimeoutError, json.JSONDecodeError) as error:
            raise AuthorizerError(AuthorizerText.TOKEN_EXCHANGE_FAILED.format(error)) from error
        if not isinstance(answer, dict):
            raise AuthorizerError(AuthorizerText.TOKEN_EXCHANGE_FAILED.format(type(answer).__name__))
        return answer


class CalendarAuthorizer:
    """Signs you in to Google once, asks for Calendar access, and saves the JSON for the GOOGLE_CALENDAR_CREDENTIALS secret."""

    def __init__(
        self,
        exchange: TokenExchange | None = None,
        browser: Callable[[str], object] = webbrowser.open,
        receiver: LoopbackReceiver | None = None,
    ) -> None:
        self._exchange = exchange or TokenExchange()
        self._browser = browser
        self._receiver = receiver

    def run(self, client_file: Path, output: Path) -> Path:
        """Run the sign-in and return where the credentials were saved."""
        client = OAuthClientFile(client_file).load()
        pkce = PkcePair()
        state = secrets.token_urlsafe(Loopback.STATE_BYTES)
        receiver = self._receiver or LoopbackReceiver()
        url = CalendarApi.AUTH_URI + Loopback.QUERY_START + urlencode(
            {
                OAuthParam.CLIENT_ID: client.client_id,
                OAuthParam.REDIRECT_URI: receiver.redirect_uri,
                OAuthParam.RESPONSE_TYPE: OAuthValue.CODE,
                OAuthParam.SCOPE: CalendarApi.SCOPE,
                OAuthParam.ACCESS_TYPE: OAuthValue.OFFLINE,
                OAuthParam.PROMPT: OAuthValue.CONSENT,
                OAuthParam.CODE_CHALLENGE: pkce.challenge,
                OAuthParam.CODE_CHALLENGE_METHOD: OAuthValue.S256,
                OAuthParam.STATE: state,
            }
        )
        print(AuthorizerText.OPEN_BROWSER.format(url))
        self._browser(url)
        print(AuthorizerText.WAITING)
        answer = receiver.wait()
        if answer.get(OAuthParam.STATE) != state:
            raise AuthorizerError(AuthorizerText.STATE_MISMATCH)
        if OAuthParam.ERROR in answer or OAuthParam.CODE not in answer:
            raise AuthorizerError(AuthorizerText.BROWSER_FAILED.format(answer.get(OAuthParam.ERROR)))
        tokens = self._exchange.exchange(client, answer[OAuthParam.CODE], pkce.verifier, receiver.redirect_uri)
        refresh_token = tokens.get(OAuthParam.REFRESH_TOKEN)
        if not isinstance(refresh_token, str) or not refresh_token:
            raise AuthorizerError(AuthorizerText.NO_REFRESH_TOKEN)
        credentials = {
            CredentialField.CLIENT_ID: client.client_id,
            CredentialField.CLIENT_SECRET: client.client_secret,
            CredentialField.REFRESH_TOKEN: refresh_token,
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(credentials, indent=AuthorizerCli.JSON_INDENT), encoding=Encoding.UTF8)
        return output


class AuthorizerCommand:
    """Command-line front of the sign-in tool."""

    def main(self, argv: list[str]) -> int:
        """Parse arguments, run the sign-in, and return the process exit code."""
        parser = argparse.ArgumentParser(description=AuthorizerText.DESCRIPTION)
        parser.add_argument(AuthorizerCli.CLIENT_FILE, type=Path, help=AuthorizerText.CLIENT_FILE_HELP)
        parser.add_argument(
            AuthorizerCli.OUTPUT,
            type=Path,
            default=Path(AuthorizerCli.DEFAULT_OUTPUT),
            help=AuthorizerText.OUTPUT_HELP,
        )
        arguments = parser.parse_args(argv)
        try:
            saved = CalendarAuthorizer().run(arguments.client_file, arguments.output)
        except AuthorizerError as error:
            print(error, file=sys.stderr)
            return 1
        print(AuthorizerText.SAVED.format(saved))
        return 0


if __name__ == ModuleName.MAIN:
    sys.exit(AuthorizerCommand().main(sys.argv[1:]))
