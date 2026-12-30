# Changelog

## 30 Dec 2026: Telegram

- The agent works with **Telegram**, WhatsApp, or both. On Telegram it needs only a bot from
  @BotFather. Text, forwarded messages, voice notes, Yes / No, questions, memory and Undo all work.
- New: `python -m tools.telegram_setup` saves the bot token and finds your Telegram user id with a
  one-time link, so a stranger who writes first is not taken for you.
- `deploy.ps1` has `-Channels`, and **Telegram alone is the default**. For an existing WhatsApp
  deployment add `-Channels whatsapp` (or `telegram,whatsapp`); without it the script stops when it
  sees `-PhoneNumberId`. `save-secrets.ps1` asks for WhatsApp's secrets only with `-Channels whatsapp`.
- Existing WhatsApp memory and buttons keep working, and nothing in Google Cloud is renamed.
- Start or `/help` on Telegram gets a short welcome. Replies and the prompt no longer name one chat
  app, and the prompt says that messages can be in any language.
- Setup guide: Telegram first; WhatsApp has its own page, `docs/SETUP_WHATSAPP.md`.
- Home and privacy pages: cover Telegram. They change on the web only with `firebase deploy`.

## 30 Dec 2026: checks on every pull request

- GitHub runs the whole test suite, with the coding-standards scan, on Windows and Linux for every
  pull request and for `main`.
- New: `CONTRIBUTING.md` (set-up, rules, how to add an AI provider), `SECURITY.md` (private
  reports) and a pull request template.

## 30 Dec 2026: public on GitHub

- Published as `chat-calendar-agent` under the MIT licence. `main` changes through pull requests.
- `.firebaserc` is no longer part of the project: copy `.firebaserc.example` and put your own
  project ID in it.
- Home page: says that changes wait for your Yes and that overlapping events are looked up.
  Privacy page: says that the remembered events are sent to the model with your message.
- Setup guide: fixed the voice note example for the local chat.
- A setting with an unknown name (for example a mistyped `EXTRACTOR`) is answered with the valid ones.
- Unused code removed, and a new coding-standards test fails the build when a class, method or
  constant is used nowhere in the agent. Commit rules are in CODING_STANDARDS.

## 5 Dec 2026: memory, changes on request, Yes before writing, clash warnings, questions

- Every add, change or removal is now proposed first ("Shall I do this?" with Yes / No) and
  written only after Yes; typing yes or no works too. No leaves the calendar as it was.
- The agent remembers the events it added or changed for you (20, for 30 days; titles, times and
  colours only). "Make the last meeting red", "move it to 4pm" or "remove the dentist" change the
  event the agent added or changed last (E1). A moved event keeps its length, and its time of
  day when only the day changes. Events you made yourself are never changed.
- A new or moved event that overlaps something already in your calendar lists up to 3 clashes
  under the proposal.
- When it is unclear which event, time or date you mean, the agent asks one question with
  answers to tap (buttons, or a "Choose" list), or you type your own answer.
- Old buttons: Yes / No on a replaced or day-old request, or tapped twice, changes nothing and
  says why. Undo also removes the events from memory.
- `deploy/deploy.ps1`: the task queue runs one message at a time; Firestore deletes
  `conversations` documents 30 days after their last change.
- Privacy page: says what the memory keeps and that the clash check reads the title and time of
  overlapping events (not stored).
- Fixes the first live run's mistake, where "change the colour of the last meeting to red"
  added a new all-day event.
- The webhook logs a warning when Meta reports that a reply could not be delivered, with Meta's
  error code and reason (no phone number). Before, such failures were invisible.
- `tools/local_chat.py`: chat with the agent in a terminal, with real Gemini and your real
  calendar and no WhatsApp (see SETUP, "Try it on your computer first").
- "Changed:" replies now say what changed (for example "colour to red"), worded like the proposal.
- Found on the first live test: Meta locked the WhatsApp account (error 131031), so replies are
  accepted but not delivered. That is for Meta's account pages, not the code. Filling in the
  business details and adding a payment method did not lift it: WhatsApp Manager shows "Account
  Restricted" until the business is verified (see [SETUP_WHATSAPP.md](SETUP_WHATSAPP.md), step 1).

## 5 Dec 2026: setup on real accounts

- `deploy/save-secrets.ps1`: asks for the Meta app secret, the WhatsApp token, the Gemini key and
  the allow-list in the terminal (hidden input, only lengths printed), makes the verify token, and
  can build `client_secret.json` from the client ID and secret.
- `deploy/deploy.ps1`: `-AllowedSenders` is optional; without it the allow-list is read from
  `secrets\allowed_senders.txt` and checked before anything is changed. gcloud's progress lines
  (written to stderr) no longer stop the script when its output is redirected, for example in a
  background job or CI; only gcloud's exit code decides whether a step failed.
- `deploy/register-number.ps1`: registers the WhatsApp number with the Cloud API (needed when Meta
  answers "Account not registered"); the 6-digit two-step PIN is chosen in the terminal, hidden.
- Default Gemini model is now `gemini-3.5-flash-lite` (code and `deploy.ps1`): Google closed
  `gemini-2.5-flash-lite` to new users and answers 404 for it.
- `site/`: home and privacy pages on Firebase Hosting, needed to publish the Google sign-in
  screen as "In production".
- First live run: a WhatsApp text from the allow-listed phone became a Blueberry calendar event,
  with the reply sent, after a Gemini "high demand" 503 was retried by Cloud Tasks.
- Setup guide covers Meta's new two-account setup (WhatsApp account + Messaging account): the
  system user needs "Everything" on the Messaging account to send, and the app must be
  subscribed to the Messaging account to receive message events.
- Setup guide rewritten from the real run: billing review wait, the public pages, the Gemini key
  from a project with no billing, a least-privilege Meta system user, secrets saved through the
  terminal.

## 4 Dec 2026: first version

- WhatsApp webhook (public Cloud Run function): Meta signature check, subscription check,
  allow-list, repeat-delivery check in Firestore, hand-over to the worker through Cloud Tasks.
- Worker (private Cloud Run function): text messages, forwarded messages and voice notes
  (up to about 5 minutes) understood by Gemini; action items added to Google Calendar with one
  colour per category; ✅ / 👌 / ⚠️ reactions; one reply per message with an Undo button.
- Undo removes the events of that message, only for its sender, only once.
- Timing rules: timed (30 minutes by default), all-day on a date, or all-day today marked
  "needs review" when no date is given; urgent items marked "‼".
- `tools/calendar_authorizer.py`: one-time Google sign-in that saves the Calendar credentials.
- `deploy/deploy.ps1`: APIs, Firestore with a 30-day TTL, service accounts, secrets, task queue,
  both functions, image clean-up policy.
- Tests: 212 unit tests with fakes and webhook fixtures, plus the coding standards scan.
