"""The shared decorators: signature guard, retry on passing errors, step timing logs."""

from __future__ import annotations

import logging
import unittest
from typing import Any

from agent.constants.http import HttpHeader
from agent.constants.limits import Limit
from agent.constants.logs import LogField, LogStageName
from agent.core import decorators
from agent.core.decorators import LogStage, RequireSignature, RetryOnTransient
from agent.core.errors import PermanentIntegrationError, TransientIntegrationError, WebhookRejected
from tests.constants.values import SampleValue


class FlakyCall:
    """A callable that fails a set number of times before it succeeds."""

    def __init__(self, failures: int, error: Exception) -> None:
        self.calls = 0
        self._failures = failures
        self._error = error

    def run(self) -> int:
        """Fail until the set number of failures is used up, then return the call count."""
        self.calls += 1
        if self.calls <= self._failures:
            raise self._error
        return self.calls


class SleepRecorder:
    """Stands in for time.sleep and remembers each wait."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


class RetryOnTransientTest(unittest.TestCase):
    """RetryOnTransient retries passing failures only, with growing waits."""

    def setUp(self) -> None:
        self.sleeper = SleepRecorder()
        self.retry = RetryOnTransient(attempts=3, base_delay=0.5, max_delay=4.0, sleeper=self.sleeper)

    def test_retries_until_the_call_succeeds(self) -> None:
        call = FlakyCall(2, TransientIntegrationError(SampleValue.MESSAGE_ID))
        with self.assertLogs(decorators.LOGGER, logging.WARNING) as captured:
            self.assertEqual(3, self.retry(call.run)())
        self.assertEqual([0.5, 1.0], self.sleeper.waits)
        self.assertEqual(2, len(captured.records))

    def test_gives_up_after_the_last_attempt(self) -> None:
        call = FlakyCall(5, TransientIntegrationError(SampleValue.MESSAGE_ID))
        with self.assertLogs(decorators.LOGGER, logging.WARNING), self.assertRaises(TransientIntegrationError):
            self.retry(call.run)()
        self.assertEqual(3, call.calls)

    def test_does_not_retry_a_permanent_failure(self) -> None:
        call = FlakyCall(1, PermanentIntegrationError(SampleValue.MESSAGE_ID))
        with self.assertRaises(PermanentIntegrationError):
            self.retry(call.run)()
        self.assertEqual(1, call.calls)
        self.assertEqual([], self.sleeper.waits)

    def test_waits_are_capped(self) -> None:
        self.assertEqual(4.0, self.retry.delay_for(10))

    def test_defaults_come_from_the_limits(self) -> None:
        default = RetryOnTransient()
        self.assertEqual(Limit.RETRY_BASE_DELAY_SECONDS, default.delay_for(1))


class LogStageTest(unittest.TestCase):
    """LogStage logs each step's outcome and duration without changing it."""

    def test_logs_a_finished_step_with_its_name_and_duration(self) -> None:
        step = LogStage(LogStageName.EXTRACT)(FlakyCall(0, TransientIntegrationError(SampleValue.MESSAGE_ID)).run)
        with self.assertLogs(decorators.LOGGER, logging.INFO) as captured:
            self.assertEqual(1, step())
        record = captured.records[0]
        self.assertEqual(LogStageName.EXTRACT, getattr(record, LogField.STAGE))
        self.assertGreaterEqual(getattr(record, LogField.DURATION_MS), 0)

    def test_logs_and_reraises_a_failed_step(self) -> None:
        error = PermanentIntegrationError(SampleValue.MESSAGE_ID)
        step = LogStage(LogStageName.EXTRACT)(FlakyCall(1, error).run)
        with self.assertLogs(decorators.LOGGER, logging.WARNING), self.assertRaises(PermanentIntegrationError) as raised:
            step()
        self.assertIs(error, raised.exception)


class RecordingCheck:
    """A signature check that remembers what it was asked and can refuse."""

    header = HttpHeader.HUB_SIGNATURE

    def __init__(self, refuse: bool) -> None:
        self.seen: list[tuple[bytes, str | None]] = []
        self._refuse = refuse

    def verify(self, body: bytes, signature_header: str | None) -> None:
        self.seen.append((body, signature_header))
        if self._refuse:
            raise WebhookRejected(SampleValue.MESSAGE_ID)


class SignedCall:
    """A request with a body and one header, the signature."""

    def __init__(self, body: bytes, signature: str) -> None:
        self.body = body
        self._signature = signature

    def header(self, name: str) -> str | None:
        return self._signature if name == HttpHeader.HUB_SIGNATURE else None


class GuardedService:
    """A service whose `receive` is guarded by RequireSignature."""

    def __init__(self, check: RecordingCheck) -> None:
        self.signature_check = check
        self.received: list[Any] = []

    @RequireSignature()
    def receive(self, request: SignedCall) -> int:
        self.received.append(request)
        return len(self.received)


class RequireSignatureTest(unittest.TestCase):
    """RequireSignature runs the check before the method, and stops on refusal."""

    def test_checked_request_reaches_the_method(self) -> None:
        service = GuardedService(RecordingCheck(refuse=False))
        request = SignedCall(SampleValue.AUDIO_BYTES, SampleValue.APP_SECRET)
        self.assertEqual(1, service.receive(request))
        self.assertEqual([(SampleValue.AUDIO_BYTES, SampleValue.APP_SECRET)], service.signature_check.seen)

    def test_refused_request_never_reaches_the_method(self) -> None:
        service = GuardedService(RecordingCheck(refuse=True))
        with self.assertRaises(WebhookRejected):
            service.receive(SignedCall(SampleValue.AUDIO_BYTES, SampleValue.APP_SECRET))
        self.assertEqual([], service.received)
