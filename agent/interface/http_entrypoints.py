"""The Cloud Run entry points, as static methods so main.py can expose them by name."""

from __future__ import annotations

from typing import Any, ClassVar

from agent.constants.channels import ChannelName
from agent.core.container import ServiceContainer
from agent.interface.http_messages import FrameworkRequestReader


class HttpEntrypoints:
    """The agent's HTTPS doors on Cloud Run: a webhook per chat app (public) and the Cloud Tasks worker (private).

    functions-framework needs plain functions; static methods read off this class are
    plain functions, so main.py binds them without any module-level function.
    """

    _container: ClassVar[ServiceContainer | None] = None
    _reader: ClassVar[FrameworkRequestReader] = FrameworkRequestReader()

    @classmethod
    def container(cls) -> ServiceContainer:
        """Return the instance's container, built on the first request."""
        if cls._container is None:
            cls._container = ServiceContainer()
        return cls._container

    @staticmethod
    def whatsapp_webhook(request: Any) -> tuple[str, int, dict[str, str]]:
        """Cloud Run function `whatsapp_webhook`: Meta's subscription check and message deliveries."""
        endpoint = HttpEntrypoints.container().webhook_endpoint(ChannelName.WHATSAPP)
        return endpoint.dispatch(HttpEntrypoints._reader.read(request)).as_response()

    @staticmethod
    def telegram_webhook(request: Any) -> tuple[str, int, dict[str, str]]:
        """Cloud Run function `telegram_webhook`: message deliveries from Telegram."""
        endpoint = HttpEntrypoints.container().webhook_endpoint(ChannelName.TELEGRAM)
        return endpoint.dispatch(HttpEntrypoints._reader.read(request)).as_response()

    @staticmethod
    def process_task(request: Any) -> tuple[str, int, dict[str, str]]:
        """Cloud Run function `process_task`: one queued message from Cloud Tasks."""
        endpoint = HttpEntrypoints.container().worker_endpoint
        return endpoint.dispatch(HttpEntrypoints._reader.read(request)).as_response()
