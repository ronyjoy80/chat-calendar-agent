# Chat calendar agent

[![tests](https://github.com/ronyjoy80/chat-calendar-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/ronyjoy80/chat-calendar-agent/actions/workflows/tests.yml)

Send or forward a message (text or voice note) to your own Telegram or WhatsApp bot, and it puts the
things to do in your Google Calendar.

- **It asks first.** The agent finds the action items and proposes them, one colour per kind of
  task, with any clash it sees. Tap **Yes** and it adds them, with an **Undo** button.
- **It remembers.** "Make the last meeting red" or "move it to 4pm" changes the event it added
  last, again after your Yes. It never changes events you made yourself.
- **It asks when unsure**, with answers to tap, instead of guessing.
- **It serves only you.** Senders who are not on your allow-list are ignored, and so are groups.

It uses **Gemini** and runs on Google Cloud's free tier. Pick one chat app or both:

| | Telegram | WhatsApp |
|---|---|---|
| What you need | a bot from @BotFather, made in a minute | a Meta business account, which Meta checks |
| Way in | official Bot API | official WhatsApp Business Cloud API |

Coming next: running it on your own computer, and a choice of AI providers, including local models.

## Quick use

You need Python 3.11.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m unittest discover -s tests -t .
```

Chat with it in the terminal, without a chat app: `.\.venv\Scripts\python -m tools.local_chat`
(needs a Gemini key and Google Calendar credentials in `secrets\`).

Set up the accounts and deploy: [docs/SETUP.md](docs/SETUP.md). WhatsApp has its own page:
[docs/SETUP_WHATSAPP.md](docs/SETUP_WHATSAPP.md).

## Your keys and your data

- Secrets are typed into the terminal, never into a chat. They stay in the git-ignored `secrets\`
  folder until the deploy copies them to Google Secret Manager.
- Chats with a Telegram bot are not end-to-end encrypted, so Telegram's servers can read them. On
  WhatsApp, Meta's Cloud API receives the messages for your bot.
- Your messages go to the AI provider. On Gemini's free tier, Google may use them to improve its
  products; a paid key switches that off.
- What is kept, and for how long, is listed in [site/privacy.html](site/privacy.html).

## Docs

- [Requirements](docs/CLEAR_REQUIREMENTS.md): scope and acceptance criteria
- [Data flow](docs/DATA_FLOW.md): from a message to a calendar event
- [Edge cases](docs/EDGE_CASES.md): failures, retries and guards
- [Architecture](docs/ARCHITECTURE.md): layers, classes and the colour map
- [Coding standards](docs/CODING_STANDARDS.md): the rules the tests enforce
- [Decision log](docs/DECISION_LOG.md): why things are the way they are
- [Changelog](docs/CHANGELOG.md)
- [Setup and deploy](docs/SETUP.md), and [adding WhatsApp](docs/SETUP_WHATSAPP.md)

## Contributing

Changes are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Report security problems privately, as
[SECURITY.md](SECURITY.md) explains.

## Licence

[MIT](LICENSE)
