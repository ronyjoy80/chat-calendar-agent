"""The actions behind each button: Yes, No, Undo, and picking an answer to a question."""

from __future__ import annotations

import logging

from agent.application.handlers.button_base import ButtonAnswer, ButtonAnswerRegistry
from agent.constants.categories import ButtonAction, LedgerStatus
from agent.constants.logs import LogMessage
from agent.constants.whatsapp import ButtonId
from agent.domain.models import HandlerOutcome, InboundMessage, LedgerRecord

LOGGER = logging.getLogger(__name__)


@ButtonAnswerRegistry.register(ButtonAction.YES)
class ConfirmAnswer(ButtonAnswer):
    """Yes: carries out the change waiting, if this button belongs to it."""

    def run(self, message: InboundMessage, payload: str) -> HandlerOutcome:
        scratchpad = self.waiting(message, payload, asks=False)
        if scratchpad is None:
            return HandlerOutcome()
        return self.services.applier.apply(message.sender, scratchpad)


@ButtonAnswerRegistry.register(ButtonAction.NO)
class DeclineAnswer(ButtonAnswer):
    """No: drops the change waiting, if this button belongs to it."""

    def run(self, message: InboundMessage, payload: str) -> HandlerOutcome:
        scratchpad = self.waiting(message, payload, asks=False)
        if scratchpad is None:
            return HandlerOutcome()
        return self.services.applier.decline(message.sender, scratchpad)


@ButtonAnswerRegistry.register(ButtonAction.PICK)
class PickAnswer(ButtonAnswer):
    """An answer to the agent's question: understood as if you had typed it, with the question in memory."""

    def run(self, message: InboundMessage, payload: str) -> HandlerOutcome:
        message_id, _, number = payload.rpartition(ButtonId.SEPARATOR)
        scratchpad = self.waiting(message, message_id, asks=True)
        if scratchpad is None:
            return HandlerOutcome()
        try:
            option = scratchpad.options[int(number)]
        except (ValueError, IndexError):
            LOGGER.info(LogMessage.BUTTON_UNKNOWN)
            self.services.messenger.send_text(message.sender, self.services.composer.button_unknown())
            return HandlerOutcome()
        return self.services.planner.plan_from(message, text=option, audio=None)


@ButtonAnswerRegistry.register(ButtonAction.UNDO)
class UndoAnswer(ButtonAnswer):
    """Undo: removes the events one of your messages added, only for its sender and only once, and forgets them."""

    def run(self, message: InboundMessage, payload: str) -> HandlerOutcome:
        services = self.services
        record = services.ledger.record(payload) if payload else None
        if not self._can_undo(record, message.sender):
            LOGGER.info(LogMessage.UNDO_REFUSED)
            services.messenger.send_text(message.sender, services.composer.undo_nothing())
            return HandlerOutcome()
        for event_id in record.event_ids:
            services.calendar.delete(event_id)
        services.ledger.mark(record.message_id, LedgerStatus.UNDONE)
        memory = services.conversation.load(message.sender).memory
        services.conversation.save_memory(message.sender, services.memory.forget(memory, record.event_ids))
        LOGGER.info(LogMessage.UNDO_DONE, len(record.event_ids))
        services.messenger.send_text(message.sender, services.composer.undone(len(record.event_ids)))
        return HandlerOutcome()

    def _can_undo(self, record: LedgerRecord | None, sender: str) -> bool:
        return (
            record is not None
            and record.sender == sender
            and bool(record.event_ids)
            and record.status != LedgerStatus.UNDONE
        )
