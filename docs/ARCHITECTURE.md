# Architecture

Ports and adapters. The application layer depends on ports (abstract classes) only, so tests
replace every outside service with an in-memory fake.

```
interface    HttpEntrypoints, WebhookEndpoint, WorkerEndpoint, FrameworkRequestReader
    │
application  WebhookIntake, MessagePipeline, ChangePlanner, ClashFinder, ChangeApplier, ReplyComposer
             handlers/: TextMessageHandler, VoiceNoteHandler, ButtonReplyHandler, WelcomeHandler,
             UnsupportedHandler
             handlers/ button answers: ConfirmAnswer, DeclineAnswer, PickAnswer, UndoAnswer
    │
ports        Channel, Messenger, CalendarGateway, MessageLedger, ConversationStore, WorkQueue,
             ActionItemExtractor, WebhookParser, SubscriptionCheck
    │
adapters     whatsapp/ (WhatsAppChannel, GraphHttpClient, WhatsAppMessenger, GraphMessageBuilder,
             WebhookPayloadParser, WebhookSignature, WebhookChallenge)
             telegram/ (TelegramChannel, TelegramBotClient, TelegramMessenger, TelegramMessageBuilder,
             TelegramUpdateParser, TelegramSecretCheck, TelegramId)
             http/ (JsonHttpClient: retries, size caps and errors for both chat apps)
             RoutingMessenger
             gemini/ (GeminiActionItemExtractor, ExtractionSchema)
             calendar/ (GoogleCalendarGateway, CalendarEventBody, CalendarEntryReader,
             CalendarCredentialsFactory)
             firestore/ (FirestoreMessageLedger, FirestoreConversationStore, ConversationCodec)
             cloud_tasks/ (CloudTasksQueue)
             local/ (ConsoleMessenger, InMemoryLedger, InMemoryConversationStore: for the local chat)
             GoogleApiErrorMapper
    │
domain       models (frozen dataclasses), ChangeRequestFactory, ExtractionAnswerReader,
             ActionItemFactory, RawFieldReader, ProposedChangeBuilder, MemoryPolicy, ChangeText,
             EventTimePolicy, ColourPolicy, EventIdentity, EventDraftBuilder,
             InboundMessageCodec, PhoneNumber, TextLimit, Clock
    │
core         ServiceContainer, SettingsLoader, Registry, decorators, errors, logging, MessageContext
constants    every string and meaningful number, one file per area (see CODING_STANDARDS.md)
prompts      extract_action_items.md + PromptTemplate + MemoryPromptWriter
```

`main.py` only binds the three Cloud Run entry names to `HttpEntrypoints` static methods.

## Chat apps

A chat app is one `Channel`: how its messages come in (`webhook()`: signature check, subscription
check, parser, allow-list) and how the agent answers there (`messenger()`).

- Each has its own public function, with only its own secrets. All of them share the queue, the
  worker, the ledger and the memory code.
- Every id a chat app hands over starts with its prefix: Telegram's look like `tg.<chat>.<message>`,
  WhatsApp's have none (they are older than the prefix). `RoutingMessenger` reads the prefix and
  answers in the right app, so the pipeline and the handlers do not know which one you use.
- `CHANNELS` on the worker says which apps it can answer in. It is `whatsapp` when missing, as in
  deployments from before the setting.

| | Telegram | WhatsApp |
|---|---|---|
| Proof that a call is real | secret header, chosen at set-up | HMAC signature of the body |
| "I'm on it" | "typing…" | blue ticks |
| Done / nothing to do / failed | 👍 / 👌 / 😢 (✅ and ⚠️ are not allowed as reactions) | ✅ / 👌 / ⚠️ |
| Answers to tap | up to 10 buttons, in full | 3 short buttons, or a "Choose" list |
| After a tap | the buttons disappear | the buttons stay |
| Reply length | 4,000 characters | 1,000 characters |

## Memory, proposals and questions

Nothing is written to the calendar until you say Yes.

- **Memory** (`MemoryPolicy`, `ConversationStore`): per sender, the last 20 events the agent added
  or changed (id, title, time, colour, when touched), 30 days. Ordered by last touch, so E1 is
  always the event it last added or changed. The model sees the E-labels in the prompt and names
  the event to change by its label; only labelled events can be changed.
- **Scratchpad** (`Scratchpad` in the same document): either the exact changes proposed (drafts
  and patches, so Yes writes what you saw) or a question with its answers. 24 hours; a new
  request replaces it.
- **ChangePlanner**: model answer → question (ask) or changes (propose with `ClashFinder`'s
  warnings) or a typed yes / no (hand to `ChangeApplier`).
- **ChangeApplier**: writes each change (insert / patch / delete, each safe to repeat), updates
  memory, records added ids for Undo, clears the scratchpad last, then replies.
- **Buttons**: `ButtonReplyHandler` sends a tap by its action word (`yes`, `no`, `pick`, `undo`)
  through `ButtonAnswerRegistry`, the same registry pattern as the message handlers.

## Patterns

- **Composition root / lazy factory**: `ServiceContainer` builds each object once per Cloud Run
  instance on first use (`functools.cached_property`), so each function only loads the settings
  and secrets it needs.
- **Registry + class decorator**: `Registry` gives each subclass its own key-to-class map.
  `@MessageHandlerRegistry.register(MessageKind.AUDIO)` adds a handler;
  `@ExtractorRegistry.register(ExtractorName.GEMINI)` adds an understanding engine;
  `@ChannelRegistry.register(ChannelName.TELEGRAM)` adds a chat app;
  `@ButtonAnswerRegistry.register(ButtonAction.YES)` adds a button action.
  A new message kind, engine or chat app is one new class, with no edits to callers.
- **Factories**: `HandlerFactory` (kind → handler), `ExtractorFactory` (`EXTRACTOR` setting →
  engine), `ChannelFactory` (name → chat app), `ChangeRequestFactory` (raw JSON → checked requests), `ActionItemFactory`,
  `CalendarCredentialsFactory`.
- **Class-based decorators**: `RequireSignature` (only calls the chat app can prove are its own), `RetryOnTransient`
  (exponential back-off for passing failures), `LogStage` (duration and outcome per step).
- **Metaclass**: `ConstantNamespaceMeta` makes constants classes read-only and not instantiable.
- **One error tree**: `AgentError` → `ConfigurationError`, `RegistryError`, `WebhookRejected`,
  `TransientIntegrationError` (retry), `PermanentIntegrationError` (give up; subclasses
  `ResponseTooLargeError`, `AudioTooLongError`, `ExtractionError`, `EventGoneError`).
- **Logging**: JSON lines for Cloud Logging (`CloudLogFormatter`), each tagged with the message id
  (`MessageContext`) and, for timed steps, the step name and duration.

## Colour map

| Category | Examples | Calendar colour (id) |
|---|---|---|
| work | meetings, work tasks | Blueberry (9) |
| deadline | submit by, last date | Tomato (11) |
| health | doctor, medicine, gym | Basil (10) |
| finance | bills, EMI, rent, fees | Banana (5) |
| family | birthdays, functions | Flamingo (4) |
| travel | trains, flights, pick-ups | Peacock (7) |
| errand | shopping, repairs, couriers | Tangerine (6) |
| learning | classes, exams | Grape (3) |
| personal | anything else | Sage (2) |
| needs review | no date given, or confidence below 0.5 | Graphite (8) |

Urgent items get "‼" before the title and keep their category colour. The map lives in
`agent/constants/calendar.py` (`CategoryColour`); a test checks every category has a distinct colour.

## Deployment

| Piece | Free-tier setting |
|---|---|
| `tg-webhook` Cloud Run function (public), entry `telegram_webhook` | python311, 512 MiB, max 1 instance, 30 s timeout, account `tg-webhook-sa` |
| `wa-webhook` Cloud Run function (public), entry `whatsapp_webhook` | the same, account `wa-webhook-sa` |
| `wa-worker` Cloud Run function (private), entry `process_task` | python311, 512 MiB, max 1 instance, 300 s timeout, account `wa-worker-sa` |
| Cloud Tasks queue `whatsapp-messages` | one task at a time, 5 attempts, back-off 10 s to 300 s, OIDC token of `wa-tasks-sa` |
| Firestore `(default)` database, collections `messages` and `conversations` | TTL on `expires_at` (30 days) |
| Secret Manager | one active version each: 4 secrets for Telegram, 5 for WhatsApp, 7 for both (6 are free) |
| Artifact Registry `cloud-run-source-deploy` | clean-up policy keeps the last 2 images |

Everything is created by [`deploy/deploy.ps1`](../deploy/deploy.ps1); steps in [SETUP.md](SETUP.md).
Only the webhooks named in `-Channels` are deployed. The worker, its accounts and the queue keep their
`wa-` and `whatsapp-` names from before Telegram, so an existing deployment is updated in place.

Around the deploy, not uploaded to Cloud Run (`.gcloudignore`):

| Piece | What it is |
|---|---|
| [`deploy/save-secrets.ps1`](../deploy/save-secrets.ps1) | asks for the Gemini key, and with `-Channels whatsapp` for WhatsApp's secrets and allow-list, in the terminal (hidden input) and writes them to the git-ignored `secrets\` folder; `deploy.ps1` uploads them to Secret Manager |
| [`tools/telegram_setup.py`](../tools/telegram_setup.py) | saves the bot token, makes the webhook secret and finds your Telegram user id with a one-time link; `deploy.ps1` runs it again with `--webhook` to tell Telegram the address |
| [`tools/local_chat.py`](../tools/local_chat.py) | chat with the agent in a terminal: the worker's own container (`LocalServiceContainer`) with the chat app replaced by the terminal and Firestore by memory; real Gemini and Calendar, keys read from `secrets\` |
| [`deploy/register-number.ps1`](../deploy/register-number.ps1) | registers the WhatsApp number with the Cloud API once, with a two-step PIN typed in the terminal |
| `site/` + `firebase.json` + `.firebaserc` (copied from `.firebaserc.example`) | two static pages (home and privacy policy) on Firebase Hosting at `PROJECT_ID.web.app`, which Google needs before the sign-in screen can be "In production" |
| Gemini key project | a second Google Cloud project with no billing account; the Gemini key comes from there, so it can only use the free tier |
