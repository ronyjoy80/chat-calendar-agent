"""Chat with the agent in a terminal: real Gemini and your real Google Calendar, with the terminal in place of the chat app.

Run from the project root:  python -m tools.local_chat
It reads the Gemini key and the Calendar credentials from the git-ignored secrets folder
(written by deploy/save-secrets.ps1 and the calendar sign-in) and never prints them.
"""

from __future__ import annotations

import argparse
import io
import os
import sys
import uuid
from collections.abc import Callable, Mapping
from functools import cached_property
from pathlib import Path
from typing import TextIO

from agent.adapters.local.console_messenger import ConsoleMessenger
from agent.adapters.local.memory_stores import InMemoryConversationStore, InMemoryLedger
from agent.constants.app import Encoding, EnvVar, ModuleName, Separator
from agent.constants.audio import AudioType
from agent.constants.categories import MessageKind
from agent.constants.local_chat import LocalChatCli, LocalChatCommandWord, LocalChatText, LocalChatValue
from agent.core.config import SettingsLoader
from agent.core.container import ServiceContainer
from agent.core.errors import AgentError, ConfigurationError
from agent.domain.models import InboundMessage
from agent.ports.conversation import ConversationStore
from agent.ports.ledger import MessageLedger
from agent.ports.messenger import Messenger
from agent.prompts.memory_writer import MemoryPromptWriter


class LocalChatError(Exception):
    """A typed line the chat cannot turn into a message (unknown command, missing voice file)."""


class LocalSecrets:
    """Puts the Gemini key and the Calendar credentials from the secrets folder into the settings, without showing them.

    A value already set in the environment wins over the file.
    """

    FILES = {
        EnvVar.GEMINI_API_KEY: LocalChatValue.GEMINI_KEY_FILE,
        EnvVar.GOOGLE_CALENDAR_CREDENTIALS: LocalChatValue.CALENDAR_FILE,
    }

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def environ(self, base: Mapping[str, str]) -> dict[str, str]:
        """Return `base` plus the two secrets, with logging quiet unless LOG_LEVEL says otherwise."""
        environ = dict(base)
        environ.setdefault(EnvVar.LOG_LEVEL, LocalChatValue.LOG_LEVEL)
        for name, file_name in self.FILES.items():
            if environ.get(name, Separator.EMPTY).strip():
                continue
            path = self._folder / file_name
            if not path.is_file():
                raise ConfigurationError(LocalChatText.MISSING_FILE.format(path))
            environ[name] = path.read_text(encoding=Encoding.UTF8).strip()
        return environ


class LocalServiceContainer(ServiceContainer):
    """The worker exactly as deployed, except that the chat app is the terminal and Firestore is memory that lasts while the chat runs."""

    def __init__(self, loader: SettingsLoader, console: ConsoleMessenger) -> None:
        super().__init__(loader)
        self.console = console

    @cached_property
    def messenger(self) -> Messenger:
        return self.console

    @cached_property
    def ledger(self) -> MessageLedger:
        return InMemoryLedger()

    @cached_property
    def conversation(self) -> ConversationStore:
        return InMemoryConversationStore()


class ChatInput:
    """Turns one typed line into the message a chat app would have delivered: text, a tap on a numbered answer, or a voice note."""

    def __init__(self, container: LocalServiceContainer) -> None:
        self._container = container

    def message(self, line: str) -> InboundMessage:
        """The message for `line`; raises LocalChatError for an unknown command or a missing voice file."""
        if line.split(maxsplit=1)[0] == LocalChatCommandWord.VOICE:
            return self._voice(line[len(LocalChatCommandWord.VOICE) :])
        button_id = self._container.console.tap(line)
        if button_id is not None:
            return self._new(MessageKind.BUTTON_REPLY, button_id=button_id)
        if line.startswith(LocalChatCommandWord.PREFIX):
            raise LocalChatError(LocalChatText.UNKNOWN_COMMAND)
        return self._new(MessageKind.TEXT, text=line)

    def _voice(self, argument: str) -> InboundMessage:
        name = argument.strip().strip(LocalChatCommandWord.QUOTES)
        if not name:
            raise LocalChatError(LocalChatText.NO_VOICE_FILE)
        path = Path(name)
        mime_type = AudioType.BY_SUFFIX.get(path.suffix.lower())
        if mime_type is None:
            raise LocalChatError(LocalChatText.UNKNOWN_AUDIO)
        if not path.is_file():
            raise LocalChatError(LocalChatText.NO_FILE.format(path))
        media_id = self._container.console.add_media(path, mime_type)
        return self._new(MessageKind.AUDIO, media_id=media_id, media_mime=mime_type)

    def _new(
        self,
        kind: MessageKind,
        text: str | None = None,
        button_id: str | None = None,
        media_id: str | None = None,
        media_mime: str | None = None,
    ) -> InboundMessage:
        # Every message gets a new id: event ids come from it, and Google never reuses an event id.
        container = self._container
        return InboundMessage(
            message_id=LocalChatValue.MESSAGE_ID.format(uuid.uuid4().hex),
            sender=LocalChatValue.SENDER,
            kind=kind,
            received_at=container.clock.now(container.zone),
            text=text,
            media_id=media_id,
            media_mime=media_mime,
            button_id=button_id,
        )


class LocalChat:
    """The read-reply loop: each line goes through the same pipeline a chat message goes through in the worker."""

    def __init__(
        self,
        container: LocalServiceContainer,
        reader: Callable[[str], str] | None = None,
        output: TextIO | None = None,
    ) -> None:
        self._container = container
        self._input = ChatInput(container)
        self._reader = reader or input
        self._output = output or sys.stdout

    def run(self) -> None:
        """Chat until /quit or the end of input."""
        self._print(LocalChatText.WELCOME)
        while True:
            try:
                line = self._reader(LocalChatText.PROMPT).strip()
            except EOFError:
                return
            if line == LocalChatCommandWord.QUIT:
                return
            if line:
                self.handle(line)

    def handle(self, line: str) -> None:
        """Act on one typed line."""
        if line == LocalChatCommandWord.MEMORY:
            self._print(self.memory())
            return
        try:
            message = self._input.message(line)
        except LocalChatError as error:
            self._print(str(error))
            return
        container = self._container
        container.ledger.claim(message)
        # One attempt only: a failure is answered with the same apology the chat app would show.
        container.pipeline.process(message, final_attempt=True)

    def memory(self) -> str:
        """What the agent remembers and what waits for an answer, as the model sees it."""
        container = self._container
        state = container.conversation.load(LocalChatValue.SENDER).at(container.clock.now(container.zone))
        return MemoryPromptWriter(container.memory).write(state)

    def _print(self, text: str) -> None:
        print(text, file=self._output, flush=True)


class LocalChatCommand:
    """Command-line front of the local chat."""

    def main(self, argv: list[str]) -> int:
        """Parse arguments, build the agent, chat, and return the process exit code."""
        parser = argparse.ArgumentParser(description=LocalChatText.DESCRIPTION)
        parser.add_argument(
            LocalChatCli.SECRETS, type=Path, default=Path(LocalChatValue.SECRETS_DIR), help=LocalChatText.SECRETS_HELP
        )
        arguments = parser.parse_args(argv)
        if isinstance(sys.stdout, io.TextIOWrapper):
            # Replies hold emoji; a redirected Windows console would otherwise fail to print them.
            sys.stdout.reconfigure(encoding=Encoding.UTF8)
        try:
            loader = SettingsLoader(LocalSecrets(arguments.secrets).environ(os.environ))
            container = LocalServiceContainer(loader, ConsoleMessenger())
            # Build everything now, so a bad key or credentials file stops the chat before the first message.
            container.pipeline
            LocalChat(container).run()
        except AgentError as error:
            print(error, file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            return 0
        return 0


if __name__ == ModuleName.MAIN:
    sys.exit(LocalChatCommand().main(sys.argv[1:]))
