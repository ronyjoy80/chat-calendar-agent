# Setup and deploy

About an hour the first time, plus waiting for Google to open a new billing account. Everything
you create stays on free tiers. Every secret goes in the project's `secrets\` folder: it is
ignored by git and never uploaded to Cloud Run. Secrets are typed into the terminal by
`deploy\save-secrets.ps1` and `tools.telegram_setup` (hidden while you type), never into a chat or a
command line.

## 0. On your computer

- Python 3.11, the Google Cloud CLI (`gcloud`, signed in with `gcloud auth login`) and the
  Firebase CLI (`npm install -g firebase-tools`, signed in with `firebase login`).
- In the project folder:

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
```

## 1. Google Cloud project and billing

1. <https://console.cloud.google.com> → project picker → **New project**. Note the **project ID**.
2. **Billing** → link a billing account. A card is needed even for the free tier; nothing here
   goes past it. A **new** billing account can stay "under review" for a while: until Google
   opens it, budgets cannot be made and the deploy (step 7) cannot run. Steps 2 to 6 work meanwhile.
   If you already have an open billing account, you can link the project to it instead and move
   it back later; make the budget below for this project only.
3. Once the account is open: **Billing → Budgets & alerts → Create budget**: this project,
   amount ₹100, alerts at 50%, 90% and 100%. You get an email if anything ever costs money.

## 2. Two public pages for the sign-in screen

Google publishes a sign-in screen ("In production", step 3) only when it has a home page, a
privacy policy and an authorized domain. The two plain pages in `site\` are those; Firebase
Hosting serves them free at `https://PROJECT_ID.web.app`.

1. The first time on this Google account: <https://console.firebase.google.com> → **Add
   project** → pick your Cloud project and accept the Firebase terms (Google Analytics can stay off).
   Without this the command below is refused with 403.
2. Copy `.firebaserc.example` to `.firebaserc`, put your project ID in it, then:

```powershell
firebase deploy --only hosting
```

Check that `https://PROJECT_ID.web.app/` and `https://PROJECT_ID.web.app/privacy.html` open.

## 3. Google Calendar sign-in (once)

1. **APIs & Services → Library → Google Calendar API → Enable**.
2. **Google Auth Platform** (OAuth consent screen):
   - **Branding**: app name (for example "Calendar Agent"), your email as support and contact,
     home page `https://PROJECT_ID.web.app/`, privacy policy
     `https://PROJECT_ID.web.app/privacy.html`, authorized domain `PROJECT_ID.web.app`.
   - **Data access → Add or remove scopes**: `https://www.googleapis.com/auth/calendar.events`.
   - **Audience**: External, then **Publish app** so the status is **In production**.
     (In "Testing", Google expires the sign-in after 7 days and the agent stops adding events.)
     Google does not need to verify it for your own use; it shows a warning instead.
3. **Clients → Create client → Desktop app** → create → **Download JSON**, and save it as
   `secrets\client_secret.json`. The secret can be downloaded only in this dialog. If the
   download does not arrive, copy the client ID and secret from the dialog instead and run
   `.\deploy\save-secrets.ps1 -Only client_secret`, which builds the same file.
4. Run the sign-in tool and allow access in the browser. Google shows "Google hasn't verified
   this app": choose **Advanced → Go to … (unsafe)**; it is your own app.

```powershell
.\.venv\Scripts\python -m tools.calendar_authorizer secrets\client_secret.json
```

It saves `secrets\calendar_credentials.json`. Check the time zone in Google Calendar
(**Settings → Time zone**): events land at the right hour either way, but the calendar shows
them in its own time zone.

## 4. Gemini key, from a project with no billing

A Gemini key from a project **with** billing uses the paid tier. Make a second, small project
that never gets a billing account, so the key can only use the free tier:

1. **New project** (for example `my-agent-gemini`). Do not link billing.
2. In that project: **APIs & Services → Library → Generative Language API → Enable**.
3. **APIs & Services → Credentials → Create credentials → API key**, then **Edit** → **Restrict
   key** → Generative Language API only. (Or <https://aistudio.google.com> → **Get API key** →
   pick this project.) Copy the key; step 6 asks for it.

## 5. Telegram bot

A bot is free, needs no company and no review.

1. In Telegram, open **@BotFather** (the one with the blue tick) → `/newbot` → choose a name and
   a username that ends in `bot`. BotFather answers with a **token**: whoever has it controls the
   bot, so do not share it.
2. Run the set-up tool and paste the token (it stays hidden):

```powershell
.\.venv\Scripts\python -m tools.telegram_setup
```

3. It prints a link that works once. Open it where you use Telegram and press **Start**: that is
   how the tool knows which Telegram user is you. Only this user may use the agent.

It writes three files in `secrets\`:

| File | What it is |
|---|---|
| `telegram_bot_token.txt` | the token from @BotFather |
| `telegram_webhook_secret.txt` | random text made for you; proves that a call comes from Telegram |
| `telegram_allowed_users.txt` | your Telegram user id (several people: separate the ids with commas) |

Run it again at any time: it asks only for what is missing. To start over with one of them, delete
its file first. The link works only before the first deploy: after that, Telegram delivers messages
to the deployed agent, not to this tool.

WhatsApp too, or instead: see [SETUP_WHATSAPP.md](SETUP_WHATSAPP.md). It needs a Meta business
account, and Meta checks the business.

## 6. Save the secrets

```powershell
.\deploy\save-secrets.ps1
```

It asks, in the terminal, for each file that is still missing in `secrets\`:

| File | What you enter |
|---|---|
| `gemini_api_key.txt` | Gemini key (step 4) |
| `client_secret.json` | only with `-Only client_secret`, if the download in step 3 failed: client ID and secret |

Secrets are hidden while you type or paste (right-click or Ctrl+Shift+V) and never printed;
it shows only each file's length. To enter one again: `-Only gemini_api_key`.

## 7. Deploy

Needs the billing account from step 1 to be open. Takes about 10 minutes the first time.

```powershell
.\deploy\deploy.ps1 -ProjectId YOUR_PROJECT_ID
```

It ends by telling Telegram where to deliver your bot's messages, so there is nothing to connect by
hand. Run it again after any code change.

Optional: `-Channels` (default `telegram`; `telegram,whatsapp` for both), `-CalendarId` (default
`primary`), `-TimeZone` (default `Asia/Kolkata`), `-GeminiModel`, `-Region` (default `us-central1`).

## 8. Try it

Open your bot in Telegram and send:

- "Meeting with Arun tomorrow 3pm" → "Shall I do this?" with Yes / No (and any clash with what
  is already in your calendar). Tap **Yes** → a blue event tomorrow at 15:00, a 👍 and a reply
  with Undo.
- "Make the last meeting red" → a proposal to change that event's colour → **Yes** → it turns
  red; no new event.
- "Move it to 4pm" → a proposal (or a question with answers to tap, if it is unclear which
  event) → type "yes" → moved.
- A voice note "pay the EB bill on Friday" → proposal → **Yes** → a yellow all-day event on Friday.
- "Hi" → 👌 only.

Logs:

```powershell
gcloud run services logs read wa-worker --region us-central1 --limit 50
```

## Try it on your computer first (no chat app)

Once steps 3, 4 and 6 are done (the Gemini key and the Calendar credentials are in `secrets\`),
you can chat with the agent in a terminal. Gemini and your calendar are real; the terminal takes the
chat app's place, so a bot, the deploy and the webhook are not needed:

```powershell
.\.venv\Scripts\python -m tools.local_chat
```

- Type a message as you would in the chat app. Answers under a reply are numbered: type `1` to tap
  the first (Yes, an answer to a question, Undo).
- `/voice C:\path\note.ogg` sends a voice note (.ogg, .opus, .mp3, .m4a or .wav, up to 1 MB).
- `/memory` shows what the agent remembers and what waits for your answer; `/quit` leaves.
- Nothing is written to the calendar until you answer yes. Memory lasts only while the chat runs.

## Later

- **New Gemini key**: `.\deploy\save-secrets.ps1 -Only gemini_api_key`, then run the deploy script
  again with `-UpdateSecrets`.
- **New bot token** (`/revoke` in @BotFather): delete `secrets\telegram_bot_token.txt`, run
  `tools.telegram_setup`, then deploy with `-UpdateSecrets`.
- `-UpdateSecrets` destroys the old versions, so they do not count towards the free tier's 6.
- **Calendar stopped working** ("sign-in failed" in the logs): run the sign-in tool again and
  deploy with `-UpdateSecrets`.
- Once deployed you may delete the files in `secrets\`. Telegram's three are needed again for every
  deploy, the others only to update secrets.
- **Someone else** may use your agent (they share your calendar): add their Telegram user id to
  `secrets\telegram_allowed_users.txt` and deploy again. To find it, let them write to the bot: the
  log of `tg-webhook` says "Ignored a message" with an id like `tg.USER_ID.12`. Anyone can write to a
  bot, so check that the time fits.
- **Stop using WhatsApp or Telegram**: deploy with the `-Channels` you want to keep. The script then
  shows the command that removes the other one's webhook.
- **Costs**: check Google Cloud **Billing → Reports** after a week (should be ₹0).
  Telegram alone stores 4 secrets, WhatsApp alone 5. Both together store 7, one more than Google's
  6 free ones, which costs a few rupees a month.
