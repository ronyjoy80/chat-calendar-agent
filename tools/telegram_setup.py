"""Connects your Telegram bot to the agent.

Run from the project root:  python -m tools.telegram_setup
It asks for the bot token (hidden while typed), finds out which Telegram user is you, and keeps
both in the git-ignored secrets folder. deploy/deploy.ps1 runs it again with --webhook, to tell
Telegram where the deployed agent is.
"""

from __future__ import annotations

import argparse
import getpass
import secrets
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent.adapters.telegram.bot_client import TelegramBotClient
from agent.adapters.telegram.payloads import TelegramMessageBuilder
from agent.constants.app import Encoding, EnvVar, ModuleName, Separator
from agent.constants.telegram import TelegramField, TelegramMethod, TelegramValue
from agent.constants.telegram_setup import TelegramSetupCli, TelegramSetupText, TelegramSetupValue
from agent.core.config import SettingsLoader, TelegramApiSettings
from agent.core.errors import AgentError


class TelegramSetupError(Exception):
    """The bot could not be connected; the message says what to do."""


class SecretFiles:
    """The bot's token, webhook secret and allowed users, one text file each in the git-ignored secrets folder."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def read(self, name: str) -> str:
        """Return a file's text, or an empty text when it is missing."""
        path = self._folder / name
        return path.read_text(encoding=Encoding.UTF8).strip() if path.is_file() else Separator.EMPTY

    def require(self, name: str) -> str:
        """Return a file's text, or stop when it is missing or empty."""
        value = self.read(name)
        if not value:
            raise TelegramSetupError(TelegramSetupText.MISSING_FILE.format(self._folder / name))
        return value

    def save(self, name: str, value: str) -> None:
        """Write a file, creating the folder when needed."""
        self._folder.mkdir(parents=True, exist_ok=True)
        (self._folder / name).write_text(value, encoding=Encoding.UTF8)


@dataclass(frozen=True, slots=True)
class BotOwner:
    """The Telegram user who opened the one-time link."""

    user_id: int
    name: str


class OwnerFinder:
    """Finds out which Telegram user is you: whoever sends the bot the code from the one-time link.

    Anyone can write to a bot, so the first person who does is not proof enough.
    """

    def __init__(self, bot: TelegramBotClient, wait_seconds: float = TelegramSetupValue.WAIT_SECONDS) -> None:
        self._bot = bot
        self._wait_seconds = wait_seconds

    def find(self, bot_name: str) -> BotOwner:
        """Show the link and wait for its code to come back."""
        code = secrets.token_hex(TelegramSetupValue.CODE_BYTES)
        print(TelegramSetupText.OPEN_LINK.format(bot=bot_name, code=code, minutes=TelegramSetupValue.WAIT_MINUTES))
        deadline = time.monotonic() + self._wait_seconds
        offset = 0
        while time.monotonic() < deadline:
            for update in self._updates(offset, TelegramSetupValue.POLL_SECONDS):
                offset = update[TelegramField.UPDATE_ID] + 1
                owner = self._owner(update.get(TelegramField.MESSAGE), code)
                if owner is not None:
                    # Asking for later updates marks this one as read, so the agent never gets the code.
                    self._updates(offset, 0)
                    return owner
        raise TelegramSetupError(TelegramSetupText.NO_ANSWER)

    def _updates(self, offset: int, wait_seconds: int) -> list[dict[str, Any]]:
        parameters = {
            TelegramField.OFFSET: offset,
            TelegramField.TIMEOUT: wait_seconds,
            TelegramField.ALLOWED_UPDATES: TelegramValue.UPDATE_KINDS,
        }
        return self._bot.call(TelegramMethod.GET_UPDATES, parameters)

    def _owner(self, message: Mapping[str, Any] | None, code: str) -> BotOwner | None:
        if message is None or code not in message.get(TelegramField.TEXT, Separator.EMPTY):
            return None
        user = message[TelegramField.FROM]
        return BotOwner(user[TelegramField.ID], user.get(TelegramField.FIRST_NAME) or TelegramSetupText.NAME_UNKNOWN)


class TelegramSetup:
    """Asks for what is missing (token, your user id) and makes the webhook secret, so the agent can be deployed."""

    def __init__(
        self,
        files: SecretFiles,
        ask_hidden: Callable[[str], str] | None = None,
        connect: Callable[[TelegramApiSettings], TelegramBotClient] = TelegramBotClient,
    ) -> None:
        self._files = files
        self._ask_hidden = ask_hidden or getpass.getpass
        self._connect = connect

    def run(self) -> None:
        """Connect the bot; files that are already there are kept."""
        token = self._files.read(TelegramSetupValue.TOKEN_FILE) or self._ask_hidden(TelegramSetupText.ASK_TOKEN).strip()
        bot = self._bot(token)
        # Saved only after Telegram has accepted it.
        name = bot.call(TelegramMethod.GET_ME, {})[TelegramField.USERNAME]
        self._files.save(TelegramSetupValue.TOKEN_FILE, token)
        print(TelegramSetupText.BOT_FOUND.format(name))
        if not self._files.read(TelegramSetupValue.WEBHOOK_SECRET_FILE):
            secret = secrets.token_hex(TelegramSetupValue.WEBHOOK_SECRET_BYTES)
            self._files.save(TelegramSetupValue.WEBHOOK_SECRET_FILE, secret)
        if not self._files.read(TelegramSetupValue.USERS_FILE):
            owner = OwnerFinder(bot).find(name)
            self._files.save(TelegramSetupValue.USERS_FILE, str(owner.user_id))
            print(TelegramSetupText.OWNER_FOUND.format(name=owner.name, user_id=owner.user_id))
            reply = TelegramMessageBuilder().text(owner.user_id, TelegramSetupText.CONNECTED_REPLY)
            bot.call(TelegramMethod.SEND_MESSAGE, reply)

    def set_webhook(self, url: str) -> None:
        """Tell Telegram to deliver the bot's messages to `url`, with the secret that proves they are Telegram's."""
        parameters = {
            TelegramField.URL: url,
            TelegramField.SECRET_TOKEN: self._files.require(TelegramSetupValue.WEBHOOK_SECRET_FILE),
            TelegramField.ALLOWED_UPDATES: TelegramValue.UPDATE_KINDS,
        }
        self._bot(self._files.require(TelegramSetupValue.TOKEN_FILE)).call(TelegramMethod.SET_WEBHOOK, parameters)

    def _bot(self, token: str) -> TelegramBotClient:
        return self._connect(SettingsLoader({EnvVar.TELEGRAM_BOT_TOKEN: token}).telegram_api())


class TelegramSetupCommand:
    """Command-line front of the setup tool."""

    def main(self, argv: list[str]) -> int:
        """Parse arguments, connect the bot or set its webhook, and return the process exit code."""
        parser = argparse.ArgumentParser(description=TelegramSetupText.DESCRIPTION)
        parser.add_argument(
            TelegramSetupCli.SECRETS,
            type=Path,
            default=Path(TelegramSetupValue.SECRETS_DIR),
            help=TelegramSetupText.SECRETS_HELP,
        )
        parser.add_argument(TelegramSetupCli.WEBHOOK, help=TelegramSetupText.WEBHOOK_HELP)
        arguments = parser.parse_args(argv)
        setup = TelegramSetup(SecretFiles(arguments.secrets))
        try:
            if arguments.webhook:
                setup.set_webhook(arguments.webhook)
                print(TelegramSetupText.WEBHOOK_SET.format(arguments.webhook))
            else:
                setup.run()
                print(TelegramSetupText.READY.format(arguments.secrets))
        except (AgentError, TelegramSetupError) as error:
            print(error, file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            return 1
        return 0


if __name__ == ModuleName.MAIN:
    sys.exit(TelegramSetupCommand().main(sys.argv[1:]))
