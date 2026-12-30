# Security

## Report a problem

Please report security problems privately, not in a public issue:
[open a private report](https://github.com/ronyjoy80/chat-calendar-agent/security/advisories/new).
Say what someone could do with it and how to repeat it. Leave real keys and phone numbers out.

Only the latest version on `main` gets fixes.

## If a key of yours leaks

Replace it at the service that issued it; deleting it from a file or from git history is not
enough. Then save the new one with `deploy\save-secrets.ps1 -Only <name>` and deploy with
`-UpdateSecrets`.

## What protects your agent

- Webhook calls without a valid signature are refused.
- Only senders on your allow-list are served; everyone else is ignored.
- Nothing is written to your calendar before your Yes.
- The worker is private: only the task queue may call it.
- Keys live in Google Secret Manager, and are never logged.
