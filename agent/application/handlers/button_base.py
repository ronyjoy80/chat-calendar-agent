"""What a tapped button can do, the registry of those actions, and the check that the request is still waiting."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from agent.application.handlers.base import HandlerServices
from agent.constants.logs import LogMessage
from agent.core.registry import Registry
from agent.domain.models import HandlerOutcome, InboundMessage, Scratchpad

LOGGER = logging.getLogger(__name__)


class ButtonAnswer(ABC):
    """One kind of tap (Yes, No, Undo, or an answer to a question), given the rest of the button id after its action word."""

    def __init__(self, services: HandlerServices) -> None:
        self.services = services

    @abstractmethod
    def run(self, message: InboundMessage, payload: str) -> HandlerOutcome:
        """Act on the tap in `message`; `payload` is the button id after "<action>:"."""

    def waiting(self, message: InboundMessage, message_id: str, asks: bool) -> Scratchpad | None:
        """Return what waits for `message_id`'s answer, or reply that it is no longer waiting and return None.

        `asks` says whether the tap answers a question (True) or a proposal (False). A newer
        request in its place gets "replaced"; nothing waiting, or a day passed, gets "stale".
        """
        services = self.services
        now = services.clock.now(services.zone)
        scratchpad = services.conversation.load(message.sender).at(now).scratchpad
        if scratchpad is not None and scratchpad.message_id == message_id and scratchpad.asks == asks:
            return scratchpad
        LOGGER.info(LogMessage.STALE_ANSWER)
        replaced = scratchpad is not None and scratchpad.message_id != message_id
        reply = services.composer.replaced() if replaced else services.composer.stale()
        services.messenger.send_text(message.sender, reply)
        return None


class ButtonAnswerRegistry(Registry):
    """Button actions by their action word (ButtonAction); an action joins with @ButtonAnswerRegistry.register(ButtonAction.X)."""

    entry_type = ButtonAnswer
