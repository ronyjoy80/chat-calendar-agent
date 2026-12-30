# Edge cases and guards

## Webhook (public)

| Case | Handling |
|---|---|
| No or wrong `X-Hub-Signature-256` | 403, nothing read or stored (`RequireSignature`) |
| Non-ASCII signature header | refused, no crash (compared as bytes) |
| Body is not JSON | 400 |
| Payload for another object (not `whatsapp_business_account`) or another field | ignored, 200 |
| Delivery-status updates (sent / delivered / read) | counted and skipped |
| Delivery status "failed" (Meta accepted a reply, then could not deliver it) | logged as a warning with Meta's error code, title and details; no phone number |
| Sender not on `ALLOWED_SENDERS` | ignored silently (no reply, so no cost) |
| Meta delivers the same message again | ledger `create()` fails → skipped |
| Queueing fails | ledger claim released, 500 → Meta delivers again later |
| Wrong verify token on the subscription check | 403 |
| Unreadable timestamp | received time = now |
| Message without id or sender | skipped |
| Image, sticker, location, contact, empty text | handled as "unsupported": short reply |

## Worker (private)

| Case | Handling |
|---|---|
| Task body cannot be read | logged, 200 (dropped: a retry cannot fix it) |
| Gemini 429 (rate limit or the free tier's daily cap), 408, 5xx, network | retried 3 times in the call, then 503 → Cloud Tasks retries with back-off (10 s to 5 min, 5 attempts) |
| Google Calendar / Graph API / Firestore passing failures | same as above |
| Last attempt still failing | ledger `failed`, ⚠️ reaction, short apology |
| Gemini answer empty, not JSON, or not an object | permanent: gives up with the apology |
| Gemini item with a bad field | that item is dropped, the rest are kept |
| Unknown category | `personal` |
| More than 10 items | first 10 kept |
| Start time without a zone | read in `TIME_ZONE` |
| End missing or not after start | start + 30 minutes |
| Only a date | all-day event (end date is the next day; Google's end is exclusive) |
| No date at all | all-day today, "needs review" colour, note in the event, reply says "today (no date given)" |
| Confidence below 0.5 | "needs review" colour and a note |
| Retry after the event was already written | same fixed event id → 409 → counted as done |
| Retry of a Yes after some changes were written | the scratchpad is cleared last, so the retry finds it; insert 409, patch again and delete 404 / 410 all count as done |
| Gemini answers differently on a retry | temperature 0 keeps answers stable; ids depend on item order, so a changed order on a retry could add a second event (rare; Undo removes the recorded ones) |
| Voice note over 1 MB (about 5 minutes) | "please keep it shorter" reply, no Gemini call |
| Voice note media URL (lives about 5 minutes) | fetched again on every attempt |
| Media URL not HTTPS | refused |
| Read receipt fails | logged, work goes on |
| Apology itself fails | logged only |
| Reply longer than 1,000 characters | cut with "…" |
| Text longer than 4,000 characters | cut before it goes to Gemini |
| Calendar refresh token revoked or expired | permanent failure; run `tools/calendar_authorizer.py` again and update the secret |
| A setting or secret missing | `ConfigurationError` → 500, logged with the setting name |

## Memory, proposals and questions

| Case | Handling |
|---|---|
| "Change the last meeting" | E1 is the event the agent added or changed last; "the last meeting" is the lowest E number that is a meeting |
| Not clear which event, time or date | no change; one question with up to 10 answers to tap, or type your own |
| More than 3 answers, or one longer than 20 characters | sent as a "Choose" list (rows cut to 24 characters, full text in the row's description) |
| Event to change is not in memory (made by you, or older than 30 days) | "I can only change those" note, nothing waits |
| A change with nothing to change (no colour, time or title understood) | dropped |
| Colour word the agent does not know | the model picks the closest of its 11 colour words; anything else is dropped |
| Moved with a new start only | keeps its length (an all-day event moved to a time gets 30 minutes) |
| Moved to a day only (no time) | a timed event keeps its time of day on the new day; an all-day event moves to that day |
| Yes tapped twice | second tap: "no longer waiting", nothing written again |
| Yes or No on a request a newer one replaced | "replaced by your newer request", nothing written |
| Yes or No over 24 hours later | "no longer waiting" |
| Yes from another number | that number has nothing waiting: "no longer waiting" |
| Typed yes / no with nothing waiting, or while a question waits | "nothing waiting for your yes or no" |
| A pick button with an unknown answer number | "That button is no longer in use." |
| Event removed by hand before Yes | reply says it is no longer in the calendar; it is forgotten |
| An event in the calendar at the new time | listed under the proposal (at most 3); all-day, free and declined events are skipped, and so is the event being moved |
| Memory full | the 20 most recently touched events are kept |
| Firestore document unreadable in part | that part is left out (an unreadable waiting change is treated as nothing waiting) |

## Undo

| Case | Handling |
|---|---|
| Tapped twice | second tap: "nothing to undo" |
| Tapped by another number | "nothing to undo", events kept |
| Button id malformed or message unknown (or older than 30 days) | "nothing to undo" |
| Unknown button action | "That button is no longer in use." |
| Event already deleted by hand | 404 / 410 counted as done |
| Undone events | forgotten from memory too |

## Cost guards

- Replies: two per change (the proposal, then "Done:") and one per question (1,000 free a month
  per number); reactions are free. A message with nothing to do gets a reaction only.
- Strangers get no reply.
- Cloud Run max 1 instance per function, 512 MiB; Artifact Registry keeps the last 2 images.
- Secret Manager: 5 active versions (free up to 6); `deploy.ps1 -UpdateSecrets` destroys old versions.

## Setup and deploy

| Case | Handling |
|---|---|
| No `-AllowedSenders` and no `secrets\allowed_senders.txt` | `deploy.ps1` stops before changing anything and names `save-secrets.ps1` |
| Allow-list not digits-only numbers (8 to 15 digits, commas between) | `deploy.ps1` stops before changing anything; `save-secrets.ps1` asks again |
| A pasted secret is empty or has spaces or line breaks | `save-secrets.ps1` asks again; nothing is written |
| A secret file missing when a secret is first created or updated | `deploy.ps1` stops with the missing path |
| gcloud prints progress to stderr while the script's output is redirected | shown as plain text; only gcloud's exit code stops the deploy |
| WhatsApp number not registered with the Cloud API ("(#133010) Account not registered", status PENDING) | nothing can be sent or received; run `deploy\register-number.ps1` once |
| Meta "(#10) You do not have WhatsApp granular permission for sending messages" | the system user lacks "Everything" on the Messaging account; replies, reactions and read ticks fail (logged), the event is still added |
| App not subscribed to the Messaging account | Meta sends no message events at all; subscribe it once (SETUP step 8) |
| Gemini model closed to new users (404) | permanent failure for that message; change `GEMINI_MODEL` |
| Billing account still under review (closed) | budgets and the deploy are refused by Google; steps that need no billing can be done meanwhile |
