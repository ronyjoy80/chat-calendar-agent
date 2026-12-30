"""From what you asked for to a proposal waiting for your Yes, or a question when the agent is unsure."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from agent.application.change_applier import ChangeApplier
from agent.application.clash_finder import ClashFinder
from agent.application.reply_composer import ReplyComposer
from agent.constants.categories import Intent
from agent.constants.limits import Limit
from agent.constants.logs import LogMessage
from agent.constants.replies import ButtonLabel, Emoji
from agent.constants.whatsapp import ButtonId
from agent.domain.change_builder import ProposedChangeBuilder
from agent.domain.clock import Clock
from agent.domain.models import (
    AudioClip,
    ConversationState,
    ExtractionRequest,
    ExtractionResult,
    HandlerOutcome,
    InboundMessage,
    ProposedChange,
    ReplyButton,
    Scratchpad,
)
from agent.ports.conversation import ConversationStore
from agent.ports.extractor import ActionItemExtractor
from agent.ports.messenger import Messenger

LOGGER = logging.getLogger(__name__)


class ChangePlanner:
    """Reads a message with what the agent remembers, then proposes the changes (with clash warnings) and waits for your Yes.

    - Changes found: kept in the scratchpad and sent as one reply with Yes / No buttons.
    - The model unsure: its question is kept and sent with the possible answers as buttons
      (or a list); a tap or a typed answer comes back here with the question in memory.
    - A typed yes / no: handed to the ChangeApplier for the change waiting.
    - A change to an event the agent does not remember: a short note that it can change only
      its own events.
    - Nothing to do: a 👌 reaction only (free).
    """

    def __init__(
        self,
        extractor: ActionItemExtractor,
        conversation: ConversationStore,
        changes: ProposedChangeBuilder,
        clashes: ClashFinder,
        applier: ChangeApplier,
        messenger: Messenger,
        composer: ReplyComposer,
        clock: Clock,
        zone: ZoneInfo,
    ) -> None:
        self._extractor = extractor
        self._conversation = conversation
        self._changes = changes
        self._clashes = clashes
        self._applier = applier
        self._messenger = messenger
        self._composer = composer
        self._clock = clock
        self._zone = zone
        self._waits = timedelta(hours=Limit.PENDING_HOURS)

    def plan_from(self, message: InboundMessage, text: str | None, audio: AudioClip | None) -> HandlerOutcome:
        """Understand `text` or `audio` from `message`'s sender and act on it."""
        now = self._clock.now(self._zone)
        state = self._conversation.load(message.sender).at(now)
        request = ExtractionRequest(text=text, audio=audio, now=now, zone=self._zone, memory=state)
        return self.plan(message, self._extractor.extract(request), state, now)

    def plan(
        self, message: InboundMessage, result: ExtractionResult, state: ConversationState, now: datetime
    ) -> HandlerOutcome:
        """Act on what `result` asks for."""
        sender = message.sender
        if result.question is not None:
            return self._ask(message, result.question, result.options, now)
        built = self._changes.build(result.requests, state.memory, message, now, result.transcript)
        if built.changes:
            return self._propose(message, built.changes, now)
        intents = {request.intent for request in result.requests}
        if Intent.CONFIRM in intents:
            return self._applier.confirm(sender, state.scratchpad)
        if Intent.DECLINE in intents:
            return self._applier.decline(sender, state.scratchpad)
        if built.unknown_targets:
            LOGGER.info(LogMessage.TARGET_MISSING, built.unknown_targets)
            self._messenger.send_text(sender, self._composer.no_target())
            return HandlerOutcome()
        self._messenger.react(sender, message.message_id, Emoji.NO_ACTION)
        return HandlerOutcome()

    def _propose(self, message: InboundMessage, changes: Sequence[ProposedChange], now: datetime) -> HandlerOutcome:
        clashes = self._clashes.find(changes)
        scratchpad = Scratchpad(message_id=message.message_id, expires_at=now + self._waits, changes=tuple(changes))
        self._conversation.hold(message.sender, scratchpad)
        buttons = [
            ReplyButton(ButtonId.YES.format(message.message_id), ButtonLabel.YES),
            ReplyButton(ButtonId.NO.format(message.message_id), ButtonLabel.NO),
        ]
        LOGGER.info(LogMessage.PROPOSED, len(changes), len(clashes))
        self._messenger.send_buttons(message.sender, self._composer.proposal(changes, clashes), buttons)
        return HandlerOutcome()

    def _ask(self, message: InboundMessage, question: str, options: Sequence[str], now: datetime) -> HandlerOutcome:
        scratchpad = Scratchpad(
            message_id=message.message_id, expires_at=now + self._waits, question=question, options=tuple(options)
        )
        self._conversation.hold(message.sender, scratchpad)
        LOGGER.info(LogMessage.ASKED, len(options))
        body = self._composer.question(question)
        if not options:
            self._messenger.send_text(message.sender, body)
            return HandlerOutcome()
        buttons = [
            ReplyButton(ButtonId.PICK.format(message.message_id, number), option)
            for number, option in enumerate(options)
        ]
        self._messenger.send_buttons(message.sender, body, buttons)
        return HandlerOutcome()
