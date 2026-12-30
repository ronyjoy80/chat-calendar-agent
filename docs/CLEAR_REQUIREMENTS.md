# Requirements

## Goal

A Telegram or WhatsApp bot that reads the messages you send or forward to it (typed text or voice notes),
finds the action items in them, and adds them to your Google Calendar with a colour per kind of
task. It remembers the events it added or changed, so you can change or remove them later, and
it asks for your Yes before it changes anything. It runs on Google Cloud's free tier.

## Constraints

- Python only. Packages: the standard library and Google's own libraries
  (`functions-framework`, `google-api-python-client`, `google-auth`, `google-cloud-firestore`,
  `google-cloud-tasks`, `google-genai`) plus `tzdata` (time-zone data).
- No third-party services or apps in between (no Twilio, n8n, Zapier, WhatsApp Web scrapers, LangChain).
- Telegram through its official **Bot API** only: a bot you create with @BotFather.
- WhatsApp through Meta's official **WhatsApp Business Platform Cloud API** only. Normal
  WhatsApp and the WhatsApp Business app have no API, so the bot has its own number and you
  send or forward messages to it.
- One chat app or both (`CHANNELS`), chosen when deploying. Telegram alone is the default.
- Understanding through the **Gemini API free tier** (model is a setting).
- Hosting on Google Cloud's free tier: Cloud Run functions, Cloud Tasks, Firestore, Secret
  Manager, Artifact Registry with a clean-up policy.
- Calendar: your primary calendar by default (`CALENDAR_ID`), time zone `Asia/Kolkata` by
  default (`TIME_ZONE`).
- Coding standards in [CODING_STANDARDS.md](CODING_STANDARDS.md), enforced by tests.

## In scope

1. Text messages and forwarded text messages.
2. Voice notes up to about 5 minutes (1 MB); longer ones get a polite "please keep it shorter".
3. Several action items per message (at most 10).
4. Categories and colours: see [ARCHITECTURE.md](ARCHITECTURE.md#colour-map).
5. Timing rules: a time gives a timed event (30 minutes when no end is given); a date alone
   gives an all-day event; no date gives an all-day event today in the "needs review" colour.
6. Urgent items get "‼" in the title and keep their category colour.
7. Items the model is unsure about (confidence below 0.5) get the "needs review" colour.
8. **Every change waits for your Yes.** A message that asks for something gets one reply,
   "Shall I do this?", listing each change with **Yes** / **No** buttons. Typing "yes" or "no"
   works too. Nothing is written to the calendar before Yes.
9. **Changes to the agent's own events:** colour, time or date, title, or removal, for the events
   the agent added or changed for you in the last 30 days. Events you made yourself are never
   touched; asking to change one gets a short note saying so.
10. **Memory:** the last 20 events the agent added or changed for you (title, time, colour only;
    never message text), for 30 days. E1 is the event it added or changed last, so "the last
    meeting" or "make it red" finds it.
11. **Scratchpad:** the one change or question waiting for your answer, for up to 24 hours. A new
    request replaces it; an answer to the replaced or expired one changes nothing and says so.
12. **Clash warnings:** a new or moved timed event is checked against your calendar; up to 3
    overlapping events are listed under the proposal. All-day events, events marked free and
    events you declined are not counted. A clash is a warning only.
13. **Questions when unsure:** if the agent cannot tell which event, time or date you mean, it asks
    one short question with up to 10 answers to tap (buttons, or a "Choose" list on WhatsApp), and you can
    type your own answer instead. A Yes / No proposal follows the answer.
14. Replies after Yes: ✅ reaction and one reply listing what was done, with an **Undo** button
    when something was added; 👌 reaction only when there is nothing to do; ⚠️ and a short
    apology when a message could not be handled. Telegram does not allow ✅ and ⚠️ as reactions, so
    👍 and 😢 stand in for them there.
15. **Undo** removes the events one message added, only for the person who sent it, only once.
16. Only senders on the allow-list are served: Telegram user ids (`TELEGRAM_ALLOWED_USERS`), WhatsApp
    numbers (`ALLOWED_SENDERS`). Others are ignored silently.
17. **Telegram:** private chats only. Start (or `/help`) gets a short welcome. Telegram shows
    "typing…" while the agent works, and a tapped message loses its buttons.
18. Memory, proposals and Undo belong to one sender in one chat app: what you added on Telegram is
    changed or undone on Telegram.

## Out of scope (for now)

- Changing or removing events you made yourself, recurring events, other calendars.
- Images and posters, group chats, your own SIM number (Meta's free test number first).
- Reading your other chats (not possible with the official APIs).

## Acceptance criteria

- `python -m unittest discover -s tests -t .` passes, including the coding standards test.
- A signed webhook delivery is queued once; a repeat delivery of the same message is skipped.
- Calls without a valid `X-Hub-Signature-256` (WhatsApp) or secret header (Telegram) are refused with 403.
- "Meeting with Arun tomorrow 3pm" is proposed with Yes / No; after Yes it is a Blueberry event
  at 15:00 tomorrow. No leaves the calendar as it was.
- A voice note "pay EB bill Friday" (any language) is proposed, and after Yes becomes a Banana
  all-day event on Friday, with the transcript in the event notes.
- A proposal at a time that overlaps an event already in the calendar lists that event.
- "Make the last meeting red" after Yes changes the event the agent last added or changed to
  Tomato; it adds no new event.
- When it is unclear which event is meant, the agent asks with answers to tap; a tap or a typed
  answer leads to the proposal.
- Yes tapped twice, Yes on a replaced or day-old proposal, or Yes from someone else changes
  nothing.
- The same message processed twice gives one event (fixed event ids).
- A message from a sender not on the allow-list, or in a Telegram group, does nothing.
- Telegram: message → Yes → event → Undo works in one chat, with every reply in that chat.
- Undo removes the events; a second Undo, or Undo by someone else, removes nothing.
- After a week of use: Google Cloud bill ₹0 (one chat app); Meta replies under 1,000 a month.
