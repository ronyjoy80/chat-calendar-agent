"""The agent's two HTTPS endpoints, written against framework-free requests."""

from __future__ import annotations

import logging

from agent.application.intake import WebhookIntake
from agent.application.pipeline import MessagePipeline
from agent.constants.http import HttpHeader, HttpMethod, HttpStatus, ResponseBody
from agent.constants.limits import Limit
from agent.constants.logs import LogMessage
from agent.core.errors import AgentError, PermanentIntegrationError, TransientIntegrationError, WebhookRejected
from agent.domain.codec import InboundMessageCodec
from agent.interface.http_messages import HttpReply, InboundHttpRequest

LOGGER = logging.getLogger(__name__)


class WebhookEndpoint:
    """Answers one chat app: the one-time subscription check (GET) and message deliveries (POST).

    A 200 tells the chat app the delivery is safe with us. A 5xx makes it deliver again later,
    which is what we want when queueing failed.
    """

    def __init__(self, intake: WebhookIntake) -> None:
        self._intake = intake

    def dispatch(self, request: InboundHttpRequest) -> HttpReply:
        """Route the request by method."""
        if request.method == HttpMethod.GET:
            return self._verify(request)
        if request.method == HttpMethod.POST:
            return self._receive(request)
        return HttpReply(ResponseBody.NOT_ALLOWED, HttpStatus.METHOD_NOT_ALLOWED)

    def _verify(self, request: InboundHttpRequest) -> HttpReply:
        try:
            return HttpReply(self._intake.verify_subscription(request.query), HttpStatus.OK)
        except WebhookRejected as error:
            LOGGER.warning(LogMessage.WEBHOOK_REJECTED, error)
            return HttpReply(ResponseBody.REJECTED, error.status)

    def _receive(self, request: InboundHttpRequest) -> HttpReply:
        try:
            self._intake.receive(request)
        except WebhookRejected as error:
            LOGGER.warning(LogMessage.WEBHOOK_REJECTED, error)
            return HttpReply(ResponseBody.REJECTED, error.status)
        except AgentError as error:
            LOGGER.error(LogMessage.WEBHOOK_FAILED, error)
            return HttpReply(ResponseBody.RETRY, HttpStatus.INTERNAL_ERROR)
        return HttpReply(ResponseBody.OK, HttpStatus.OK)


class WorkerEndpoint:
    """Receives one queued message from Cloud Tasks and runs it; a 503 asks Cloud Tasks to try again later.

    A task body that cannot be read is dropped with a 200, because no retry can fix it.
    """

    def __init__(
        self,
        pipeline: MessagePipeline,
        codec: InboundMessageCodec,
        max_attempts: int = Limit.TASK_MAX_ATTEMPTS,
    ) -> None:
        self._pipeline = pipeline
        self._codec = codec
        self._max_attempts = max_attempts

    def dispatch(self, request: InboundHttpRequest) -> HttpReply:
        """Run the queued message in `request`."""
        if request.method != HttpMethod.POST:
            return HttpReply(ResponseBody.NOT_ALLOWED, HttpStatus.METHOD_NOT_ALLOWED)
        try:
            message = self._codec.decode(request.body)
        except PermanentIntegrationError as error:
            LOGGER.error(LogMessage.TASK_DROPPED, error)
            return HttpReply(ResponseBody.DROPPED, HttpStatus.OK)
        try:
            self._pipeline.process(message, final_attempt=self.attempt(request) >= self._max_attempts)
        except TransientIntegrationError as error:
            LOGGER.warning(LogMessage.TASK_RETRY, error)
            return HttpReply(ResponseBody.RETRY, HttpStatus.SERVICE_UNAVAILABLE)
        except AgentError as error:
            LOGGER.error(LogMessage.WORKER_FAILED, error)
            return HttpReply(ResponseBody.FAILED, HttpStatus.INTERNAL_ERROR)
        return HttpReply(ResponseBody.OK, HttpStatus.OK)

    def attempt(self, request: InboundHttpRequest) -> int:
        """Return which attempt this is (1-based), from Cloud Tasks' retry-count header."""
        try:
            return int(request.header(HttpHeader.TASK_RETRY_COUNT) or 0) + 1
        except ValueError:
            return 1
