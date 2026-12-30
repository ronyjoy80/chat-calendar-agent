"""Handler for taps on reply buttons and list rows."""

from __future__ import annotations

import logging

from agent.application.handlers import button_actions  # noqa: F401  (registers the button actions)
from agent.application.handlers.base import MessageHandler, MessageHandlerRegistry
from agent.application.handlers.button_base import ButtonAnswer, ButtonAnswerRegistry
from agent.constants.app import Separator
from agent.constants.categories import MessageKind
from agent.constants.logs import LogMessage
from agent.constants.whatsapp import ButtonId
from agent.core.errors import RegistryError
from agent.domain.models import HandlerOutcome, InboundMessage

LOGGER = logging.getLogger(__name__)


@MessageHandlerRegistry.register(MessageKind.BUTTON_REPLY)
class ButtonReplyHandler(MessageHandler):
    """Sends each tap to the action its id names ("yes:", "no:", "undo:", "pick:"); an unknown id gets a short note."""

    def handle(self, message: InboundMessage) -> HandlerOutcome:
        action, _, payload = (message.button_id or Separator.EMPTY).partition(ButtonId.SEPARATOR)
        try:
            answer_class: type[ButtonAnswer] = ButtonAnswerRegistry.resolve(action)
        except RegistryError:
            LOGGER.info(LogMessage.BUTTON_UNKNOWN)
            self.services.messenger.send_text(message.sender, self.services.composer.button_unknown())
            return HandlerOutcome()
        return answer_class(self.services).run(message, payload)
