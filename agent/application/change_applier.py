"""After your Yes: write the waiting changes to the calendar, remember them, and tell you what was done."""

from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from agent.application.reply_composer import ReplyComposer
from agent.constants.categories import ChangeKind
from agent.constants.logs import LogMessage
from agent.constants.replies import ButtonLabel, Emoji
from agent.constants.whatsapp import ButtonId
from agent.core.errors import EventGoneError
from agent.domain.clock import Clock
from agent.domain.memory_policy import MemoryPolicy
from agent.domain.models import CreatedEvent, HandlerOutcome, MemoryEntry, ReplyButton, Scratchpad
from agent.ports.calendar import CalendarGateway
from agent.ports.conversation import ConversationStore
from agent.ports.ledger import MessageLedger
from agent.ports.messenger import Messenger

LOGGER = logging.getLogger(__name__)


class ChangeApplier:
    """Carries out (or drops) the change waiting for your answer.

    Yes: each change is written (insert, patch or delete), memory is updated so E1 is the
    event touched last, new event ids go to the ledger so Undo keeps working, and one reply
    lists what was done (with Undo when something was added). Every calendar call is safe to
    repeat, so a retried Yes does not add or change anything twice. The scratchpad is cleared
    only after all of that, so a failure halfway leaves the change waiting for the retry.
    """

    def __init__(
        self,
        calendar: CalendarGateway,
        conversation: ConversationStore,
        ledger: MessageLedger,
        messenger: Messenger,
        composer: ReplyComposer,
        memory: MemoryPolicy,
        clock: Clock,
        zone: ZoneInfo,
    ) -> None:
        self._calendar = calendar
        self._conversation = conversation
        self._ledger = ledger
        self._messenger = messenger
        self._composer = composer
        self._memory = memory
        self._clock = clock
        self._zone = zone

    def confirm(self, sender: str, scratchpad: Scratchpad | None) -> HandlerOutcome:
        """A yes: apply the waiting changes, or say nothing is waiting."""
        if scratchpad is None or scratchpad.asks:
            return self._nothing_waiting(sender)
        return self.apply(sender, scratchpad)

    def decline(self, sender: str, scratchpad: Scratchpad | None) -> HandlerOutcome:
        """A no: drop the waiting changes and say nothing was changed."""
        if scratchpad is None or scratchpad.asks:
            return self._nothing_waiting(sender)
        self._conversation.drop(sender, scratchpad.message_id)
        LOGGER.info(LogMessage.DECLINED)
        self._messenger.send_text(sender, self._composer.declined())
        return HandlerOutcome()

    def apply(self, sender: str, scratchpad: Scratchpad) -> HandlerOutcome:
        """Write every waiting change and report what was done."""
        now = self._clock.now(self._zone)
        created: list[CreatedEvent] = []
        remembered: list[MemoryEntry] = []
        forgotten: list[str] = []
        lines: list[str] = []
        gone = 0
        for change in scratchpad.changes:
            if change.kind is ChangeKind.CREATE and change.draft is not None:
                event = self._calendar.insert(change.draft)
                created.append(event)
                draft = event.draft
                remembered.append(MemoryEntry(event.event_id, draft.summary, draft.timing, draft.colour_id, now))
                lines.append(self._composer.done_line(change))
            elif change.kind is ChangeKind.UPDATE and change.target is not None and change.patch is not None:
                try:
                    self._calendar.update(change.target.event_id, change.patch, self._zone.key)
                except EventGoneError:
                    # Removed by hand since: forget it and say so, and carry on with the rest.
                    gone += 1
                    forgotten.append(change.target.event_id)
                    lines.append(self._composer.gone_line(change.target))
                    continue
                remembered.append(change.target.patched(change.patch, now))
                lines.append(self._composer.done_line(change))
            elif change.kind is ChangeKind.DELETE and change.target is not None:
                self._calendar.delete(change.target.event_id)
                forgotten.append(change.target.event_id)
                lines.append(self._composer.done_line(change))
        self._update_memory(sender, remembered, forgotten, now)
        if created:
            self._ledger.record_events(scratchpad.message_id, [event.event_id for event in created])
        self._conversation.drop(sender, scratchpad.message_id)
        LOGGER.info(LogMessage.APPLIED, len(lines) - gone, gone)
        self._report(sender, scratchpad.message_id, lines, created)
        return HandlerOutcome(events=tuple(created))

    def _update_memory(self, sender: str, remembered: list[MemoryEntry], forgotten: list[str], now: datetime) -> None:
        current = self._conversation.load(sender).memory
        memory = self._memory.remember(self._memory.forget(current, forgotten), remembered, now)
        self._conversation.save_memory(sender, memory)

    def _report(self, sender: str, message_id: str, lines: list[str], created: list[CreatedEvent]) -> None:
        self._messenger.react(sender, message_id, Emoji.DONE)
        body = self._composer.done(lines, added=bool(created))
        if created:
            undo = ReplyButton(ButtonId.UNDO.format(message_id), ButtonLabel.UNDO)
            self._messenger.send_buttons(sender, body, [undo])
        else:
            self._messenger.send_text(sender, body)

    def _nothing_waiting(self, sender: str) -> HandlerOutcome:
        LOGGER.info(LogMessage.NOTHING_WAITING)
        self._messenger.send_text(sender, self._composer.nothing_waiting())
        return HandlerOutcome()
