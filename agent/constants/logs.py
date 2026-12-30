"""Log vocabulary: message templates (%s style), step names and structured-log field names."""

from agent.constants.base import ConstantNamespace


class LogMessage(ConstantNamespace):
    """Log line templates; values are passed as logging arguments, never formatted in place."""

    WEBHOOK_REJECTED = "Webhook call rejected: %s"
    WEBHOOK_FAILED = "Webhook call failed, the chat app will retry: %s"
    STATUS_SKIPPED = "Skipped %d delivery status update(s)"
    DELIVERY_FAILED = "WhatsApp could not deliver a reply: error %s, %s (%s)"
    SENDER_BLOCKED = "Ignored a message from a sender not on the allow-list"
    DUPLICATE_SKIPPED = "Skipped a repeat delivery"
    QUEUED = "Queued a %s message"
    CLAIM_RELEASED = "Released the ledger claim so the chat app's retry can queue it again"
    STAGE_DONE = "%s done in %.0f ms"
    STAGE_FAILED = "%s failed after %.0f ms: %s"
    RETRYING = "%s hit a passing error (try %d of %d), retrying in %.1f s: %s"
    PROCESSED = "Processed: %d event(s) added"
    GAVE_UP = "Gave up on this message: %s"
    COURTESY_FAILED = "Telegram refused %s, which only affects how the chat looks: %s"
    MARK_READ_FAILED = "Could not mark the message as read: %s"
    APOLOGY_FAILED = "Could not tell the user about the failure: %s"
    TASK_DROPPED = "Dropped a task whose body cannot be read: %s"
    TASK_RETRY = "Asking Cloud Tasks to retry: %s"
    WORKER_FAILED = "Worker failed, Cloud Tasks will retry: %s"
    UNDO_DONE = "Undo removed %d event(s)"
    UNDO_REFUSED = "Undo refused: no events of this sender for that message"
    AUDIO_TOO_LONG = "Voice note is over the size cap"
    PROPOSED = "Proposed %d change(s) with %d clash(es); waiting for yes or no"
    ASKED = "Asked which one was meant, with %d option(s)"
    APPLIED = "Applied %d change(s), %d event(s) no longer there"
    DECLINED = "The waiting change was declined"
    NOTHING_WAITING = "A yes or no arrived with nothing waiting"
    STALE_ANSWER = "An answer arrived for a request that is no longer waiting"
    TARGET_MISSING = "%d change(s) named an event that is not in memory"
    BUTTON_UNKNOWN = "A tap on a button the agent does not know"


class LogStageName(ConstantNamespace):
    """Names of the steps timed by the LogStage decorator."""

    INTAKE = "webhook.intake"
    ENQUEUE = "tasks.enqueue"
    WHATSAPP_DOWNLOAD = "whatsapp.download_media"
    WHATSAPP_SEND = "whatsapp.send"
    TELEGRAM_DOWNLOAD = "telegram.download_media"
    TELEGRAM_SEND = "telegram.send"
    EXTRACT = "gemini.extract"
    CALENDAR_INSERT = "calendar.insert"
    CALENDAR_DELETE = "calendar.delete"
    CALENDAR_UPDATE = "calendar.update"
    CALENDAR_LIST = "calendar.list"
    PROCESS = "worker.process"


class LogField(ConstantNamespace):
    """Field names of one structured log line (Cloud Logging reads severity and message)."""

    SEVERITY = "severity"
    MESSAGE = "message"
    LOGGER = "logger"
    TIME = "time"
    STAGE = "stage"
    DURATION_MS = "duration_ms"
    MESSAGE_ID = "message_id"
    EXCEPTION = "exception"
    EXTRA_KEYS = (STAGE, DURATION_MS)
