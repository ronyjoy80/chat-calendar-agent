"""Cloud Run entry names. Deploy with --function telegram_webhook or whatsapp_webhook (public), or process_task (private)."""

from agent.interface.http_entrypoints import HttpEntrypoints

telegram_webhook = HttpEntrypoints.telegram_webhook
whatsapp_webhook = HttpEntrypoints.whatsapp_webhook
process_task = HttpEntrypoints.process_task
