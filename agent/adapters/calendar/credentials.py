"""Builds Google credentials that act as you from the stored OAuth client and refresh token."""

from __future__ import annotations

import json

from google.oauth2.credentials import Credentials

from agent.constants.calendar import CalendarApi, CredentialField
from agent.constants.errors import ErrorMessage
from agent.core.errors import ConfigurationError


class CalendarCredentialsFactory:
    """Turns the GOOGLE_CALENDAR_CREDENTIALS secret into credentials that add events as you, so reminders behave like events you made."""

    def __init__(self, credentials_json: str) -> None:
        self._credentials_json = credentials_json

    def build(self) -> Credentials:
        """Return credentials; the access token is fetched on first use and refreshed by google-auth."""
        try:
            data = json.loads(self._credentials_json)
            client_id = data[CredentialField.CLIENT_ID]
            client_secret = data[CredentialField.CLIENT_SECRET]
            refresh_token = data[CredentialField.REFRESH_TOKEN]
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise ConfigurationError(ErrorMessage.CREDENTIALS_INVALID) from error
        if not all(isinstance(value, str) and value for value in (client_id, client_secret, refresh_token)):
            raise ConfigurationError(ErrorMessage.CREDENTIALS_INVALID)
        return Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri=CalendarApi.TOKEN_URI,
            client_id=client_id,
            client_secret=client_secret,
            scopes=[CalendarApi.SCOPE],
        )
