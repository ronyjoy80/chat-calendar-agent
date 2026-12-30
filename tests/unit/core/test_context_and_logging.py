"""The current-message context and the JSON log format built on it."""

from __future__ import annotations

import json
import logging
import sys
import unittest

from agent.constants.logs import LogField, LogStageName
from agent.core.context import MessageContext
from agent.core.observability import CloudLogFormatter
from tests.constants.values import SampleText, SampleValue


class MessageContextTest(unittest.TestCase):
    """MessageContext marks the message being handled and restores the previous one."""

    def test_no_message_outside_a_scope(self) -> None:
        self.assertIsNone(MessageContext.current_id())

    def test_scope_sets_and_restores_the_id(self) -> None:
        with MessageContext.scope(SampleValue.MESSAGE_ID) as current:
            self.assertEqual(SampleValue.MESSAGE_ID, current)
            with MessageContext.scope(SampleValue.OTHER_MESSAGE_ID):
                self.assertEqual(SampleValue.OTHER_MESSAGE_ID, MessageContext.current_id())
            self.assertEqual(SampleValue.MESSAGE_ID, MessageContext.current_id())
        self.assertIsNone(MessageContext.current_id())


class CloudLogFormatterTest(unittest.TestCase):
    """CloudLogFormatter writes one JSON object per record with the fields Cloud Logging reads."""

    def setUp(self) -> None:
        self.formatter = CloudLogFormatter()

    def record(self, level: int = logging.INFO, exc_info: object = None) -> logging.LogRecord:
        return logging.LogRecord(
            SampleValue.PROJECT, level, SampleValue.PROJECT, 1, SampleText.MESSAGE, None, exc_info  # type: ignore[arg-type]
        )

    def test_writes_severity_message_and_logger(self) -> None:
        payload = json.loads(self.formatter.format(self.record(logging.WARNING)))
        self.assertEqual(logging.getLevelName(logging.WARNING), payload[LogField.SEVERITY])
        self.assertEqual(SampleText.MESSAGE, payload[LogField.MESSAGE])
        self.assertEqual(SampleValue.PROJECT, payload[LogField.LOGGER])
        self.assertIn(LogField.TIME, payload)
        self.assertNotIn(LogField.MESSAGE_ID, payload)

    def test_adds_the_current_message_id_and_step_fields(self) -> None:
        record = self.record()
        setattr(record, LogField.STAGE, LogStageName.EXTRACT)
        setattr(record, LogField.DURATION_MS, 12)
        with MessageContext.scope(SampleValue.MESSAGE_ID):
            payload = json.loads(self.formatter.format(record))
        self.assertEqual(SampleValue.MESSAGE_ID, payload[LogField.MESSAGE_ID])
        self.assertEqual(LogStageName.EXTRACT, payload[LogField.STAGE])
        self.assertEqual(12, payload[LogField.DURATION_MS])

    def test_includes_the_exception(self) -> None:
        try:
            raise ValueError(SampleText.MESSAGE)
        except ValueError:
            record = self.record(logging.ERROR, sys.exc_info())
        payload = json.loads(self.formatter.format(record))
        self.assertIn(SampleText.MESSAGE, payload[LogField.EXCEPTION])
