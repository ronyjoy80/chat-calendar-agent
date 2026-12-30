"""Cloud Run entry names. Deploy with --function whatsapp_webhook (public) or --function process_task (private)."""

from agent.interface.http_entrypoints import HttpEntrypoints

whatsapp_webhook = HttpEntrypoints.whatsapp_webhook
process_task = HttpEntrypoints.process_task
