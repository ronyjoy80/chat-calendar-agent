# Data flow

```
You ──text / voice note / forwarded message──▶ bot number (WhatsApp Cloud API)
                                                   │  POST webhook (HTTPS, signed by Meta)
                                                   ▼
wa-webhook  (Cloud Run function, public)  HttpEntrypoints.whatsapp_webhook → WebhookEndpoint
   1. RequireSignature: X-Hub-Signature-256 = HMAC-SHA256(body, app secret), else 403
   2. WebhookPayloadParser: messages out, delivery-status updates only counted; a "failed"
      status is logged with Meta's error code, title and details (Meta reports undelivered
      replies only this way, after it has accepted them)
   3. senders not on ALLOWED_SENDERS are dropped (logged, no reply)
   4. FirestoreMessageLedger.claim: create messages/{sha256(message id)}; exists → repeat, skipped
   5. CloudTasksQueue.enqueue: task = POST to the worker with an OIDC token of wa-tasks-sa
      (fails → claim released, 500, Meta delivers again)
   6. 200 to Meta in well under a second
                                                   │  Cloud Tasks (one at a time, retries with back-off, 5 attempts)
                                                   ▼
wa-worker   (Cloud Run function, private: only wa-tasks-sa may call it)
            HttpEntrypoints.process_task → WorkerEndpoint → MessagePipeline
   7. mark the message read (blue ticks; failure ignored)
   8. HandlerFactory picks the handler by message kind (MessageHandlerRegistry)
      text   → TextMessageHandler
      audio  → VoiceNoteHandler: Graph API /{media-id} → temporary URL → download (≤ 1 MB)
      button → ButtonReplyHandler (see "Buttons" below)
      other  → UnsupportedHandler ("I read text and voice notes only")
   9. ChangePlanner loads conversations/{sha256(sender)}: memory (E1 = touched last) and the
      scratchpad (dropped when over 24 h old)
  10. GeminiActionItemExtractor: prompt (now, zone, categories, colours, memory) + text or audio
      → JSON in a fixed schema → ChangeRequestFactory checks every field
      → either requests (create / update / delete / confirm / decline) or a question with options
  11. question → scratchpad holds it → reply with answer buttons or a "Choose" list
      changes  → ProposedChangeBuilder (new events as exact drafts; changes only for remembered
                 events) → ClashFinder (events.list over each new time) → scratchpad holds the
                 changes → one "Shall I do this?" reply with Yes / No
      typed yes / no → ChangeApplier (below) with what waits
      unknown event  → short note that it changes only its own events
      nothing        → 👌 reaction
  12. ledger status done (or failed, with ⚠️ and an apology, when it gave up)

After Yes (a tap or a typed yes): ChangeApplier
  a. each change: events.insert / events.patch / events.delete as you (each safe to repeat)
  b. memory: removed events forgotten, added or changed ones put first (E1)
  c. ledger.record_events for added events, so Undo works
  d. scratchpad cleared (last, so a failure above leaves it waiting for the retry)
  e. ✅ reaction on your request, one "Done:" reply (with Undo when something was added)
```

## State

| Where | What | Life |
|---|---|---|
| Firestore `messages/{sha256(message id)}` | message id, sender, kind, status (queued / done / undone / failed), event ids, times | 30 days (TTL on `expires_at`) |
| Firestore `conversations/{sha256(sender)}` | memory: up to 20 events the agent added or changed (id, title, time, colour, when touched); the one change or question waiting | memory 30 days from the last write (TTL on `expires_at`); waiting part 24 hours |
| Cloud Tasks queue `whatsapp-messages` | one task per new message, run one at a time | until done or 5 attempts |
| Google Calendar | events with fixed ids, tagged `extendedProperties.private.source = whatsapp-agent` | yours |
| Secret Manager | 5 secrets (see [SETUP.md](SETUP.md)) | until replaced |

## Boundaries

- Only the webhook is public. It needs the app secret and verify token, Firestore and the queue.
- Only the worker holds the WhatsApp token, the Gemini key and the Calendar credentials.
- Each function's service account can read only its own secrets.
- The webhook answers Meta fast; all slow work (download, Gemini, Calendar) runs in the worker.

## Buttons

Each button id is `<action>:<message id>`. A tap (a reply button or a list row) arrives as a new
webhook message and goes through the same steps 1-8; `ButtonReplyHandler` sends it by its action
word to one of the registered answers:

| Id | Answer |
|---|---|
| `yes:{id}` | apply the changes waiting for message `{id}` |
| `no:{id}` | drop them; "OK, I changed nothing." |
| `pick:{id}:{n}` | answer `n` of the question asked for message `{id}`, understood as if typed |
| `undo:{id}` | remove the events message `{id}` added, only for its sender, only once; forget them |

Yes, No and a pick act only when the scratchpad still holds that message's request. Otherwise
the reply says it was replaced by a newer request, or that it is no longer waiting.

The queue runs one task at a time, so a tap and a new message never change the same memory at
once.
