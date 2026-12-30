# Security

## Report a problem

Please report security problems privately, not in a public issue:
[open a private report](https://github.com/ronyjoy80/chat-calendar-agent/security/advisories/new).
Say what someone could do with it and how to repeat it. Leave real keys and phone numbers out.

Only the latest version on `main` gets fixes.

## If a key of yours leaks

Replace it at the service that issued it; deleting it from a file or from git history is not
enough. For a Telegram bot, send `/revoke` to @BotFather. Then save the new one as
[docs/SETUP.md](docs/SETUP.md#later) describes, and deploy with `-UpdateSecrets`.

## What protects your agent

- Webhook calls without WhatsApp's valid signature, or Telegram's secret header, are refused.
- Only senders on your allow-list are served; everyone else is ignored. On Telegram only private
  chats count: adding the bot to a group does nothing.
- Nothing is written to your calendar before your Yes.
- The worker is private: only the task queue may call it.
- Keys live in Google Secret Manager, and are never logged. Telegram puts the bot token in its web
  addresses, so the agent never logs an address either.
