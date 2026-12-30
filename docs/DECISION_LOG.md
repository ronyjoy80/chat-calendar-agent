# Decision log

## DL-001 (4 Dec 2026): Official Cloud API with a bot number you forward to

Normal WhatsApp and the WhatsApp Business app have no API. Reading them needs WhatsApp Web
scrapers, which are third-party, against WhatsApp's terms, and can get the number banned. The
WhatsApp Business Platform Cloud API is official and free to receive on. The cost: the bot has
its own number and cannot see your other chats, so you send or forward messages to it.

## DL-002 (4 Dec 2026): Gemini free tier for understanding text and voice

One Gemini call both transcribes a voice note and finds the action items, in any language. The
free tier is enough for personal use. Google may use free-tier content to improve its products;
attaching billing to the AI Studio key switches that off, with no code change. The model is a
setting (`GEMINI_MODEL`) and the engine is chosen through `ExtractorRegistry`, so another engine
is one new class.

## DL-003 (4 Dec 2026): Webhook and worker split with Cloud Tasks in between

Meta expects a fast 200 and retries otherwise. The webhook only checks, claims and queues; the
worker does the slow work. Cloud Tasks gives retries with back-off and signs calls to the private
worker with an OIDC token. Both are free at this volume.

## DL-004 (4 Dec 2026): Idempotency by Firestore claim and fixed event ids

Meta may deliver a message more than once, and Cloud Tasks retries. A Firestore `create()` on
the message id makes the claim atomic (a repeat is skipped). Each event's id comes from the
message id and the item's position, so a retried insert gets 409 and counts as done instead of
adding a second event. Gemini runs at temperature 0 so a retry gives the same items.

## DL-005 (4 Dec 2026): Calendar access as you, through a refresh token

A service account would write to its own calendar; sharing yours with it makes reminders and
"created by" behave differently. `tools/calendar_authorizer.py` signs you in once (loopback
redirect with PKCE, standard library only) and saves client id, client secret and refresh token
as one secret. The OAuth consent screen must be **In production**: in "Testing" Google expires
refresh tokens after 7 days. Scope is `calendar.events` only.

## DL-006 (4 Dec 2026): Reactions for status, one reply per message

Since 1 Oct 2026 Meta bills replies, with 1,000 free a month per number; reactions are free.
The agent reacts ✅ / 👌 / ⚠️ and sends at most one reply per message with events (the list and
an Undo button). Strangers get nothing.

## DL-007 (4 Dec 2026): Standard library HTTP for the Graph API

`urllib` is enough for a few JSON calls and a media download, and keeps the dependency list to
Google's libraries.

## DL-008 (4 Dec 2026): Coding standards enforced by a test

Classes only, every file under 600 lines, strings only in constants packages, docstrings on every
module and class. An AST scan in the test suite fails the build on any break, and a second test
feeds it bad samples to prove it catches each kind.

## DL-009 (4 Dec 2026): Python 3.11 runtime

The local interpreter is 3.11 and the code uses 3.11 features (`StrEnum`, dataclass slots,
`Template.get_identifiers`). Deploys use the `python311` base image so tests and cloud match.

## DL-010 (4 Dec 2026): Sign-in listener waits for the redirect that carries `state`

A browser may request `/favicon.ico` or open an idle connection to the local listener. The
listener keeps serving until the request carrying `state` arrives (or 5 minutes pass), with a
10-second limit per connection, so a stray request can neither end nor hang the sign-in.

## DL-011 (5 Dec 2026): Gemini key from a project with no billing

A Gemini key made in a project that has billing is served on the paid tier. The key is made in a
second, small project that never gets a billing account, restricted to the Generative Language
API, so the agent can only use the free tier and can never be charged for Gemini. Moving to the
paid tier later means making a key in a billed project and saving it again; no code changes.

## DL-012 (5 Dec 2026): Public home and privacy pages on Firebase Hosting

Google publishes a sign-in screen as "In production" only with a home page, a privacy policy and
an authorized domain; in "Testing" the Calendar sign-in expires after 7 days. Two plain static
pages in `site/` are served free by Firebase Hosting at `PROJECT_ID.web.app` (a public suffix, so
it can be the authorized domain). They hold no personal data. Kept out of the Cloud Run upload.

## DL-013 (5 Dec 2026): Least-privilege Meta system user

The permanent WhatsApp token belongs to a system user with the Employee role, given only
"Develop app" on the app and "Messages" on the WhatsApp account, with the two WhatsApp
permissions and no expiry. An Admin system user is not needed and would widen what a leaked
token can do. (Widened for Meta's Messaging account by DL-015.)

## DL-014 (5 Dec 2026): Secrets and the allow-list entered in the terminal

`deploy/save-secrets.ps1` reads each secret with hidden input and prints only its length, so no
secret passes through a chat, a screenshot, a command line or the shell history. The allow-list
of phone numbers is saved the same way in `secrets\allowed_senders.txt`, and `deploy.ps1` reads it
when `-AllowedSenders` is not given, checking it is digits-only numbers before changing anything.

## DL-015 (5 Dec 2026): Meta's two-account setup; the system user gets the Messaging account

Since late 2026 Meta splits a new WhatsApp setup into a WhatsApp account (holds the number; no
API yet) and a Messaging account (the old WhatsApp Business Account: templates, billing,
webhooks). Sending, even a reply inside the 24-hour window, needs the system user on the
Messaging account, and the only level there that includes sending is "Everything". So DL-013's
least privilege now reads: app "Develop app", WhatsApp account "Phone numbers (view only)" and
"Messages", Messaging account "Everything". The token lives only in Secret Manager, readable by
the worker's account alone. "Phone numbers (view and manage)" is given only for the one-time
registration (`deploy/register-number.ps1`) and taken back after.

## DL-016 (5 Dec 2026): Default Gemini model gemini-3.5-flash-lite

Google closed `gemini-2.5-flash-lite` to new users (404). `gemini-3.5-flash-lite` answered the
extraction request correctly with the free-tier key on the v1 API the client uses. A fixed model
name is kept rather than a "latest" alias, so behaviour does not change underneath the agent.
Its "high demand" 503 answers are passing errors: retried in the call, then by Cloud Tasks.

## DL-017 (5 Dec 2026): Every change waits for your Yes

The first live run turned "change the colour of the last meeting to red" into a new all-day
event: the agent knew only "add" and wrote without asking. Now every add, change or removal is
proposed first, in one reply with Yes / No buttons, and written only after Yes (a tap or a typed
yes). It costs a second reply per change (still far under the 1,000 free a month) and removes
wrong writes entirely. The proposal keeps the exact drafts and patches, so Yes writes what you
saw even if the model would answer differently on a second read.

## DL-018 (5 Dec 2026): Memory of the agent's own events; E1 is the one touched last

Per sender, a Firestore document (`conversations/{sha256(number)}`) keeps up to 20 events the
agent added or changed, for 30 days: id, title, time and colour only, never message text. The
prompt lists them as E1, E2..., newest touch first, so "the last meeting" or "it" points at the
event the agent last added or changed (decided on 5 Dec 2026). The model names the
event by label, and only labelled events can be changed: events you made yourself are never
touched, so a misread can at worst propose a change to the agent's own event, which you still
have to approve.

## DL-019 (5 Dec 2026): A scratchpad holds one proposal or one question

The waiting part of the same document holds either the proposed changes or a question with its
answers, for up to 24 hours (WhatsApp's reply window). A new request replaces it. Button ids
carry the message id they belong to (`yes:`, `no:`, `pick:`), so a tap on an old or replaced
message is recognised and refused with a plain reply instead of acting on the wrong request.
The applier writes first and clears the scratchpad last; insert (fixed id, 409), patch and
delete (404 / 410) are all safe to repeat, so a retried Yes finishes the job without doubling it.

## DL-020 (5 Dec 2026): Ask when unsure, with answers to tap

When the model cannot tell which event, time or date is meant, it returns a short question and
2 to 10 answers instead of guessing. Up to 3 short answers become reply buttons; more, or longer,
become a WhatsApp list ("Choose", 10 rows). Typing your own answer works too. A tapped answer is
handled exactly like the same text typed, with the question in the prompt, and leads to the
usual Yes / No proposal.

## DL-021 (5 Dec 2026): Clash warnings from events.list; queue runs one task at a time

A new or moved timed event is checked with `events.list` (timeMin / timeMax, single events, at
most 10) under the existing `calendar.events` scope, so no new sign-in is needed. Up to 3
overlapping events are listed under the proposal; all-day, free ("transparent"), declined and
the event being moved are skipped. A clash is only a warning. The Cloud Tasks queue now runs one
task at a time (`--max-concurrent-dispatches=1`), so a Yes and a new message from the same
person never change the same memory document at once; a person's messages arrive seconds apart,
so the queue never builds up.

## DL-022 (5 Dec 2026): A local chat that runs the deployed pipeline

Meta can reach the agent only at a public HTTPS address, and a tunnel to this computer would
need a third-party service, which the constraints rule out. So the WhatsApp leg is tested only
when deployed. Everything else can be tried locally: `tools/local_chat.py` subclasses the
deployed `ServiceContainer` and swaps only three objects (the messenger for the terminal, the
ledger and the conversation store for in-memory ones). The planner, the applier, Gemini and the
Calendar are the deployed classes, so a run in the terminal behaves as the worker does. Message
ids are random, because event ids are made from them and Google never reuses an event id.

## DL-023 (30 Dec 2026): Public under MIT, changed through pull requests

The project is public as `chat-calendar-agent`: the name covers more chat apps than WhatsApp. MIT
lets anyone use, change and share it. Every change after the first one comes as a pull request
with its tests, docs and changelog entry. Each person's own values (project ID, phone numbers,
keys) stay out of the repository: they live in git-ignored files, with an example file where the
shape matters.

## DL-024 (30 Dec 2026): A port for chat apps; the id says which one

Meta's business check can take a long time, and a Telegram bot takes a minute, so the agent now supports
both. A chat app is one `Channel` (webhook side and answering side) in a registry, picked by
`CHANNELS`. The worker has to know where to answer: rather than add a field to every message, task
and stored document, each Telegram id starts with `tg.` and `RoutingMessenger` reads it. WhatsApp's
ids keep no prefix, so stored memory, queued tasks and old Undo buttons keep working. Each app has its
own public function, so each webhook can read only its own secrets. One consequence: a private chat's
id is the person's user id, so your own Cloud logs, which carry message ids, hold it too.

## DL-025 (30 Dec 2026): Find the owner with a one-time link

The agent must serve only its owner, and Telegram shows people their name, not their user id. Taking
whoever writes first is unsafe, because anyone can find a bot and write to it. The set-up tool prints
a link with a random code; Telegram sends that code to the bot when its owner presses Start, and only
that user goes on the allow-list. No third-party "what is my id" bot is needed.

## DL-026 (30 Dec 2026): Telegram's looks are courtesies

Reactions, "typing…" and removing tapped buttons may be refused, for example on an old
message. They only change how the chat looks, so a refusal is logged and the work goes on: an
event must not be missing, or added twice, because a 👍 failed. Replies are not courtesies: they
are retried like any other step.

## DL-027 (30 Dec 2026): One HTTP client that never shows an address

Both chat apps are plain JSON over HTTPS, so they share `JsonHttpClient` (standard library): retries,
size caps and error mapping are written and tested once. Telegram puts the bot token inside every web
address, so the client leaves addresses out of errors and logs for both.

## DL-028 (30 Dec 2026): Keep the `wa-` names in Google Cloud

The worker, its accounts and the queue are called `wa-…` and `whatsapp-messages`. New names would
leave an existing deployment with two workers and two queues, one of them forgotten. They are only
labels, so they stay; Telegram's own webhook is `tg-webhook`.
