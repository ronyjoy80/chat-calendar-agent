"""Structured logging for Cloud Logging: one JSON object per line, tagged with the message being handled."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any, ClassVar

from agent.constants.logs import LogField
from agent.core.context import MessageContext


class CloudLogFormatter(logging.Formatter):
    """Writes each log record as a JSON line Cloud Logging understands, so logs can be filtered by message id and step."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            LogField.SEVERITY: record.levelname,
            LogField.MESSAGE: record.getMessage(),
            LogField.LOGGER: record.name,
            LogField.TIME: datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
        }
        message_id = MessageContext.current_id()
        if message_id is not None:
            payload[LogField.MESSAGE_ID] = message_id
        for key in LogField.EXTRA_KEYS:
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload[LogField.EXCEPTION] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


class LoggingSetup:
    """Points the root logger at stdout with the JSON formatter, once per Cloud Run instance."""

    _configured: ClassVar[bool] = False

    @classmethod
    def configure(cls, level: str) -> None:
        """Install the JSON handler at `level`; later calls only change the level."""
        root = logging.getLogger()
        root.setLevel(level.upper())
        if cls._configured:
            return
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(CloudLogFormatter())
        root.handlers = [handler]
        cls._configured = True
