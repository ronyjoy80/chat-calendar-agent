"""Creates the handler for a message kind."""

from __future__ import annotations

from agent.application.handlers.base import HandlerServices, MessageHandler, MessageHandlerRegistry
from agent.constants.categories import MessageKind


class HandlerFactory:
    """Creates the handler registered for a message kind and gives it the shared services."""

    def __init__(
        self,
        services: HandlerServices,
        registry: type[MessageHandlerRegistry] = MessageHandlerRegistry,
    ) -> None:
        self._services = services
        self._registry = registry

    def create(self, kind: MessageKind) -> MessageHandler:
        """Return a handler for `kind`."""
        handler_class: type[MessageHandler] = self._registry.resolve(kind)
        return handler_class(self._services)
