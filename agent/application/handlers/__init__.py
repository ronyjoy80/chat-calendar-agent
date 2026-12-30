"""Message handlers. Importing this package registers every handler with MessageHandlerRegistry."""

# Imported for their @MessageHandlerRegistry.register side effect; a new handler module is added here.
from agent.application.handlers import audio, buttons, text, unsupported, welcome  # noqa: F401
