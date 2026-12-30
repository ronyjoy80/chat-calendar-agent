"""The worker side: run one queued message to the end."""

from __future__ import annotations

import logging

from agent.application.handlers.factory import HandlerFactory
from agent.application.reply_composer import ReplyComposer
from agent.constants.categories import LedgerStatus
from agent.constants.logs import LogMessage, LogStageName
from agent.constants.replies import Emoji
from agent.core.context import MessageContext
from agent.core.decorators import LogStage
from agent.core.errors import AgentError, PermanentIntegrationError, TransientIntegrationError
from agent.domain.models import HandlerOutcome, InboundMessage
from agent.ports.ledger import MessageLedger
from agent.ports.messenger import Messenger

LOGGER = logging.getLogger(__name__)


class MessagePipeline:
    """Runs one queued message through its handler and decides whether Cloud Tasks should try again.

    - Passing failure (Gemini busy, Google 5xx): raised, so the worker answers 503 and Cloud
      Tasks retries with back-off; on the last attempt it is treated as a final failure.
    - Final failure: logged, the ledger marks the message failed, and you get a short apology.
    """

    def __init__(
        self,
        handlers: HandlerFactory,
        messenger: Messenger,
        ledger: MessageLedger,
        composer: ReplyComposer,
    ) -> None:
        self._handlers = handlers
        self._messenger = messenger
        self._ledger = ledger
        self._composer = composer

    @LogStage(LogStageName.PROCESS)
    def process(self, message: InboundMessage, final_attempt: bool) -> HandlerOutcome | None:
        """Handle `message`; return None when it was given up on."""
        with MessageContext.scope(message.message_id):
            self._mark_read(message)
            try:
                outcome = self._handlers.create(message.kind).handle(message)
            except TransientIntegrationError as error:
                if not final_attempt:
                    raise
                self._give_up(message, error)
                return None
            except PermanentIntegrationError as error:
                self._give_up(message, error)
                return None
            self._ledger.mark(message.message_id, LedgerStatus.DONE)
            LOGGER.info(LogMessage.PROCESSED, len(outcome.events))
            return outcome

    def _mark_read(self, message: InboundMessage) -> None:
        # Blue ticks are a courtesy; failing to show them must not stop the work.
        try:
            self._messenger.mark_read(message.message_id)
        except AgentError as error:
            LOGGER.warning(LogMessage.MARK_READ_FAILED, error)

    def _give_up(self, message: InboundMessage, error: AgentError) -> None:
        LOGGER.error(LogMessage.GAVE_UP, error)
        try:
            self._ledger.mark(message.message_id, LedgerStatus.FAILED)
            self._messenger.react(message.sender, message.message_id, Emoji.FAILED)
            self._messenger.send_text(message.sender, self._composer.failed())
        except AgentError as apology_error:
            LOGGER.warning(LogMessage.APOLOGY_FAILED, apology_error)
