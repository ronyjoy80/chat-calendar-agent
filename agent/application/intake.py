"""The webhook side: take in a chat app's deliveries quickly and safely."""

from __future__ import annotations

import logging
from collections.abc import Mapping

from agent.constants.logs import LogMessage, LogStageName
from agent.core.context import MessageContext
from agent.core.decorators import LogStage, RequireSignature, SignedRequest
from agent.core.errors import AgentError
from agent.domain.models import InboundMessage, IntakeReport
from agent.ports.channel import ChannelWebhook
from agent.ports.ledger import MessageLedger
from agent.ports.queue import WorkQueue

LOGGER = logging.getLogger(__name__)


class WebhookIntake:
    """Answers the chat app's subscription check and, for real deliveries, queues only new messages from allowed senders.

    Steps for a delivery: signature check (RequireSignature) -> parse -> drop senders not on
    the allow-list -> claim in the ledger (repeat deliveries stop here) -> queue for the
    worker. If queueing fails the claim is released and the error goes up, so the webhook
    answers 500 and the chat app delivers the message again.
    """

    def __init__(self, webhook: ChannelWebhook, ledger: MessageLedger, queue: WorkQueue) -> None:
        self.signature_check = webhook.signature_check
        self._webhook = webhook
        self._ledger = ledger
        self._queue = queue

    def verify_subscription(self, query: Mapping[str, str]) -> str:
        """Return the answer to the chat app's one-time GET check."""
        return self._webhook.challenge.answer(query)

    @RequireSignature()
    @LogStage(LogStageName.INTAKE)
    def receive(self, request: SignedRequest) -> IntakeReport:
        """Take in one signed webhook delivery."""
        batch = self._webhook.parser.parse(request.body)
        if batch.status_updates:
            LOGGER.debug(LogMessage.STATUS_SKIPPED, batch.status_updates)
        for failure in batch.failures:
            LOGGER.warning(LogMessage.DELIVERY_FAILED, failure.code, failure.title, failure.details)
        queued = duplicates = blocked = 0
        for message in batch.messages:
            with MessageContext.scope(message.message_id):
                if message.sender not in self._webhook.allowed_senders:
                    LOGGER.info(LogMessage.SENDER_BLOCKED)
                    blocked += 1
                elif self._take(message):
                    queued += 1
                else:
                    duplicates += 1
        return IntakeReport(
            queued=queued,
            duplicates=duplicates,
            blocked=blocked,
            status_updates=batch.status_updates,
        )

    def _take(self, message: InboundMessage) -> bool:
        if not self._ledger.claim(message):
            LOGGER.info(LogMessage.DUPLICATE_SKIPPED)
            return False
        try:
            self._queue.enqueue(message)
        except AgentError:
            self._ledger.release(message.message_id)
            LOGGER.warning(LogMessage.CLAIM_RELEASED)
            raise
        LOGGER.info(LogMessage.QUEUED, message.kind.value)
        return True
