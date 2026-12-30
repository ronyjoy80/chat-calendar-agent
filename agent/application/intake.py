"""The webhook side: take in Meta's deliveries quickly and safely."""

from __future__ import annotations

import logging
from collections.abc import Mapping

from agent.constants.logs import LogMessage, LogStageName
from agent.core.context import MessageContext
from agent.core.decorators import LogStage, RequireSignature, SignatureCheck, SignedRequest
from agent.core.errors import AgentError
from agent.domain.models import InboundMessage, IntakeReport
from agent.ports.ledger import MessageLedger
from agent.ports.queue import WorkQueue
from agent.ports.webhook import SubscriptionCheck, WebhookParser

LOGGER = logging.getLogger(__name__)


class WebhookIntake:
    """Answers Meta's subscription check and, for real deliveries, queues only new messages from allowed senders.

    Steps for a delivery: signature check (RequireSignature) -> parse -> drop senders not on
    the allow-list -> claim in the ledger (repeat deliveries stop here) -> queue for the
    worker. If queueing fails the claim is released and the error goes up, so the webhook
    answers 500 and Meta delivers the message again.
    """

    def __init__(
        self,
        signature_check: SignatureCheck,
        challenge: SubscriptionCheck,
        parser: WebhookParser,
        ledger: MessageLedger,
        queue: WorkQueue,
        allowed_senders: frozenset[str],
    ) -> None:
        self.signature_check = signature_check
        self._challenge = challenge
        self._parser = parser
        self._ledger = ledger
        self._queue = queue
        self._allowed_senders = allowed_senders

    def verify_subscription(self, query: Mapping[str, str]) -> str:
        """Return hub.challenge for Meta's one-time GET check."""
        return self._challenge.answer(query)

    @RequireSignature()
    @LogStage(LogStageName.INTAKE)
    def receive(self, request: SignedRequest) -> IntakeReport:
        """Take in one signed webhook delivery."""
        batch = self._parser.parse(request.body)
        if batch.status_updates:
            LOGGER.debug(LogMessage.STATUS_SKIPPED, batch.status_updates)
        for failure in batch.failures:
            LOGGER.warning(LogMessage.DELIVERY_FAILED, failure.code, failure.title, failure.details)
        queued = duplicates = blocked = 0
        for message in batch.messages:
            with MessageContext.scope(message.message_id):
                if message.sender not in self._allowed_senders:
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
