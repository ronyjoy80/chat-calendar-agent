"""Values for driving main.py through functions-framework."""

from agent.constants.base import ConstantNamespace


class FrameworkSample(ConstantNamespace):
    """Entry names (as passed to --function) and the request path."""

    MAIN_FILE = "main.py"
    CONTAINER_ATTRIBUTE = "_container"
    WEBHOOK_TARGET = "whatsapp_webhook"
    TELEGRAM_TARGET = "telegram_webhook"
    WORKER_TARGET = "process_task"
    ROOT_PATH = "/"
