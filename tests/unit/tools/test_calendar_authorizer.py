"""The one-time Google sign-in tool: client file, PKCE, the local redirect listener, the token swap and the saved file."""

from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import tempfile
import threading
import unittest
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import urlopen

from agent.constants.app import Encoding
from agent.constants.calendar import CalendarApi, CredentialField, EventIdFormat
from agent.constants.oauth import AuthorizerText, OAuthParam, OAuthValue
from tests.constants.tools import AuthorizerSample
from tests.support.doubles import FakeOpener
from tools.calendar_authorizer import (
    AuthorizerCommand,
    AuthorizerError,
    CalendarAuthorizer,
    LoopbackReceiver,
    OAuthClient,
    OAuthClientFile,
    PkcePair,
    TokenExchange,
)


class BrowserStandIn:
    """Plays the browser after sign-in: asks for a favicon, then follows Google's redirect to the local listener."""

    def __init__(self, state: str | None = None, error: str | None = None) -> None:
        self._state = state
        self._error = error
        self.opened: list[str] = []

    def __call__(self, url: str) -> bool:
        self.opened.append(url)
        query = parse_qs(urlparse(url).query)
        redirect_uri = query[OAuthParam.REDIRECT_URI][0]
        answer = {OAuthParam.STATE: self._state or query[OAuthParam.STATE][0]}
        answer.update({OAuthParam.ERROR: self._error} if self._error else {OAuthParam.CODE: AuthorizerSample.CODE})
        threading.Thread(target=self.visit, args=(redirect_uri, answer), daemon=True).start()
        return True

    def visit(self, redirect_uri: str, answer: dict[str, str]) -> None:
        """Request the favicon (not the answer), then the redirect with the sign-in answer."""
        urlopen(redirect_uri + AuthorizerSample.FAVICON).read()
        urlopen(redirect_uri + AuthorizerSample.QUERY_START + urlencode(answer)).read()


class AuthorizerFiles:
    """A temporary folder holding the client file and the output path."""

    def __init__(self, test: unittest.TestCase, client_json: str = AuthorizerSample.INSTALLED_JSON) -> None:
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.client_file = self.folder / AuthorizerSample.CLIENT_FILE
        self.client_file.write_text(client_json, encoding=Encoding.UTF8)
        self.output = self.folder / AuthorizerSample.OUTPUT_FILE


class OAuthClientFileTest(unittest.TestCase):
    """OAuthClientFile reads Desktop or Web client files and refuses anything else."""

    def test_installed_and_web_clients_are_read(self) -> None:
        for client_json in (AuthorizerSample.INSTALLED_JSON, AuthorizerSample.WEB_JSON):
            with self.subTest(client_json=client_json):
                client = OAuthClientFile(AuthorizerFiles(self, client_json).client_file).load()
                self.assertEqual(OAuthClient(AuthorizerSample.CLIENT_ID, AuthorizerSample.CLIENT_SECRET), client)

    def test_other_files_are_refused(self) -> None:
        for client_json in (AuthorizerSample.NO_SECRET_JSON, AuthorizerSample.LIST_JSON, AuthorizerSample.NOT_JSON):
            with self.subTest(client_json=client_json), self.assertRaises(AuthorizerError):
                OAuthClientFile(AuthorizerFiles(self, client_json).client_file).load()
        with self.assertRaises(AuthorizerError):
            OAuthClientFile(Path(AuthorizerSample.MISSING_FILE)).load()


class PkcePairTest(unittest.TestCase):
    """The challenge is the unpadded base64url SHA-256 of the verifier (RFC 7636, S256)."""

    def test_challenge_matches_the_verifier(self) -> None:
        pair = PkcePair()
        digest = hashlib.sha256(pair.verifier.encode(Encoding.ASCII)).digest()
        expected = base64.urlsafe_b64encode(digest).decode(Encoding.ASCII).rstrip(EventIdFormat.PADDING)
        self.assertEqual(expected, pair.challenge)
        self.assertNotEqual(pair.verifier, PkcePair().verifier)


class LoopbackReceiverTest(unittest.TestCase):
    """The listener ignores stray requests and gives up after its wait."""

    def test_nothing_arriving_is_an_error(self) -> None:
        with self.assertRaises(AuthorizerError) as raised:
            LoopbackReceiver(wait_seconds=0.2).wait()
        self.assertEqual(AuthorizerText.NO_ANSWER, str(raised.exception))


class TokenExchangeTest(unittest.TestCase):
    """The sign-in code is swapped with the PKCE verifier; refusals are reported."""

    def exchange(self, *outcomes: bytes | BaseException) -> tuple[TokenExchange, FakeOpener]:
        opener = FakeOpener(*outcomes)
        return TokenExchange(opener), opener  # type: ignore[arg-type]

    def client(self) -> OAuthClient:
        return OAuthClient(AuthorizerSample.CLIENT_ID, AuthorizerSample.CLIENT_SECRET)

    def test_code_and_verifier_are_sent(self) -> None:
        exchange, opener = self.exchange(AuthorizerSample.TOKEN_ANSWER)
        tokens = exchange.exchange(self.client(), AuthorizerSample.CODE, AuthorizerSample.VERIFIER, AuthorizerSample.REDIRECT_URI)
        form = parse_qs(opener.requests[0].data.decode(Encoding.UTF8))
        self.assertEqual(CalendarApi.TOKEN_URI, opener.requests[0].full_url)
        self.assertEqual([AuthorizerSample.VERIFIER], form[OAuthParam.CODE_VERIFIER])
        self.assertEqual([OAuthValue.AUTHORIZATION_CODE], form[OAuthParam.GRANT_TYPE])
        self.assertEqual(AuthorizerSample.REFRESH_TOKEN, tokens[OAuthParam.REFRESH_TOKEN])

    def test_refusals_are_reported(self) -> None:
        refusal = HTTPError(
            CalendarApi.TOKEN_URI, 400, AuthorizerSample.HTTP_REASON, Message(), io.BytesIO(AuthorizerSample.TOKEN_ERROR)
        )
        for outcome in (refusal, AuthorizerSample.LIST_ANSWER):
            exchange, _ = self.exchange(outcome)
            with self.subTest(outcome=outcome), self.assertRaises(AuthorizerError):
                exchange.exchange(self.client(), AuthorizerSample.CODE, AuthorizerSample.VERIFIER, AuthorizerSample.REDIRECT_URI)


class CalendarAuthorizerTest(unittest.TestCase):
    """The whole sign-in, with a stand-in browser and token endpoint."""

    def run_sign_in(self, browser: BrowserStandIn, token_answer: bytes = AuthorizerSample.TOKEN_ANSWER) -> AuthorizerFiles:
        files = AuthorizerFiles(self)
        exchange = TokenExchange(FakeOpener(token_answer))  # type: ignore[arg-type]
        authorizer = CalendarAuthorizer(exchange=exchange, browser=browser, receiver=LoopbackReceiver(wait_seconds=5))
        with contextlib.redirect_stdout(io.StringIO()):
            authorizer.run(files.client_file, files.output)
        return files

    def test_sign_in_saves_the_credentials(self) -> None:
        browser = BrowserStandIn()
        files = self.run_sign_in(browser)
        saved = json.loads(files.output.read_text(encoding=Encoding.UTF8))
        self.assertEqual(
            {
                CredentialField.CLIENT_ID: AuthorizerSample.CLIENT_ID,
                CredentialField.CLIENT_SECRET: AuthorizerSample.CLIENT_SECRET,
                CredentialField.REFRESH_TOKEN: AuthorizerSample.REFRESH_TOKEN,
            },
            saved,
        )
        query = parse_qs(urlparse(browser.opened[0]).query)
        self.assertEqual([CalendarApi.SCOPE], query[OAuthParam.SCOPE])
        self.assertEqual([OAuthValue.S256], query[OAuthParam.CODE_CHALLENGE_METHOD])
        self.assertEqual([OAuthValue.OFFLINE], query[OAuthParam.ACCESS_TYPE])
        self.assertEqual([OAuthValue.CONSENT], query[OAuthParam.PROMPT])

    def test_answer_for_another_request_is_refused(self) -> None:
        with self.assertRaises(AuthorizerError) as raised:
            self.run_sign_in(BrowserStandIn(state=AuthorizerSample.WRONG_STATE))
        self.assertEqual(AuthorizerText.STATE_MISMATCH, str(raised.exception))

    def test_declined_sign_in_is_reported(self) -> None:
        with self.assertRaises(AuthorizerError):
            self.run_sign_in(BrowserStandIn(error=AuthorizerSample.ACCESS_DENIED))

    def test_missing_refresh_token_is_reported(self) -> None:
        with self.assertRaises(AuthorizerError) as raised:
            self.run_sign_in(BrowserStandIn(), AuthorizerSample.TOKEN_ANSWER_WITHOUT_REFRESH)
        self.assertEqual(AuthorizerText.NO_REFRESH_TOKEN, str(raised.exception))


class AuthorizerCommandTest(unittest.TestCase):
    """The command line returns 1 with a message when the sign-in cannot start."""

    def test_bad_client_file_exits_with_one(self) -> None:
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = AuthorizerCommand().main([AuthorizerSample.MISSING_FILE])
        self.assertEqual(1, code)
        self.assertIn(AuthorizerText.CLIENT_FILE_INVALID, errors.getvalue())
