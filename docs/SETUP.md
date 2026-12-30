# Setup and deploy

About an hour the first time, plus waiting for Google to open a new billing account. Everything
you create stays on free tiers. Every secret goes in the project's `secrets\` folder: it is
ignored by git and never uploaded to Cloud Run. Secrets are typed into the terminal by
`deploy\save-secrets.ps1` (hidden while you type), never into a chat or a command line.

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

## 5. WhatsApp (Meta)

1. <https://developers.facebook.com> → register as a developer (phone check) → **My Apps →
   Create app** → use case **Connect with customers through WhatsApp** → create or pick a
   business portfolio.
2. **WhatsApp → API Setup** (Step 1, "Try it out"): Meta gives you a free **test number**. Note
   its **Phone number ID** and its **Messaging account ID**. Under the recipient list, add your
   own phone number and confirm the code (up to 5 numbers).

   Since late 2026 Meta splits a new setup in two, both listed in Business settings: a
   **WhatsApp account** (holds the phone number; its ID is not usable in the API yet) and a
   **Messaging account** (the old "WhatsApp Business Account": templates, billing, webhooks).
   API calls about the account use the **Messaging account ID**.
3. **App settings → Basic → App secret → Show**. Copy it; step 6 asks for it.
4. A token that does not expire: <https://business.facebook.com> → **Settings → Users → System
   users → Add** (role **Employee**) → **Assign assets**:
   - your app: **Develop app**;
   - **WhatsApp accounts** → your test number's account: **Phone numbers (view only)** and
     **Messages**;
   - **Messaging accounts** → your Messaging account: **Everything**. It is the only level that
     includes sending; without it Meta refuses every reply with "(#10) You do not have WhatsApp
     granular permission for sending messages".

   Then **Generate token** → your app → expiry **Never** → permissions
   `whatsapp_business_messaging` and `whatsapp_business_management`. Copy the token; step 6 asks
   for it.
5. Once the token is saved (step 6): if your phone says the test number "is not on WhatsApp", or
   Meta answers "(#133010) Account not registered", the number is not registered with the Cloud
   API yet. Give the system user **Phone numbers (view and manage)** on the WhatsApp account for
   a moment, then register the number; you choose a 6-digit PIN in the terminal, which becomes the
   number's two-step verification PIN (keep it):

```powershell
.\deploy\register-number.ps1 -PhoneNumberId YOUR_PHONE_NUMBER_ID
```

   It ends with status **CONNECTED**. Set the system user back to **Phone numbers (view only)**.
   Your phone can then find the test number (or open `https://wa.me/` followed by its digits).
6. Business verification. Replies may work for the first hour or so. Meta then restricts a new
   account until the business is verified: the worker still sends, but the webhook logs "WhatsApp
   could not deliver a reply: error 131031, Business Account locked", and **WhatsApp Manager →
   Overview** shows "Account Restricted". Filling in the business details and adding a payment
   method (Billing & payments → Messaging accounts) do not lift it on their own. Verification
   (Business settings → Security Center) checks the legal name, the address and the phone number,
   each against a document that shows it in full, written exactly as you entered it. Accepted:
   certificate of incorporation, business licence or permit, bank statement or bank letter, and,
   for the address and the phone only, a water, gas, electricity or phone bill. The same document
   can be uploaded for all three. Personal ID or tax cards and prepaid top-up receipts are not
   accepted. As the website, Meta refuses shared domains such as `web.app`.

## 6. Save the secrets

```powershell
.\deploy\save-secrets.ps1
```

It asks, in the terminal, for each file that is still missing in `secrets\`:

| File | What you enter |
|---|---|
| `wa_app_secret.txt` | Meta app secret (step 5.3) |
| `wa_access_token.txt` | WhatsApp permanent token (step 5.4) |
| `gemini_api_key.txt` | Gemini key (step 4) |
| `wa_verify_token.txt` | nothing: random text is made for you |
| `allowed_senders.txt` | your WhatsApp number with country code, digits only (several: commas) |
| `client_secret.json` | only if the download in step 3 failed: client ID and secret |

Secrets are hidden while you type or paste (right-click or Ctrl+Shift+V) and never printed;
it shows only each file's length. To enter one again: `-Only wa_access_token` (or any name above
without its extension).

## 7. Deploy

Needs the billing account from step 1 to be open. Takes about 10 minutes the first time.

```powershell
.\deploy\deploy.ps1 -ProjectId YOUR_PROJECT_ID -PhoneNumberId YOUR_PHONE_NUMBER_ID
```

The allow-list comes from `secrets\allowed_senders.txt` (or pass `-AllowedSenders`). Optional:
`-CalendarId` (default `primary`), `-TimeZone` (default `Asia/Kolkata`), `-GeminiModel`,
`-Region` (default `us-central1`). Run it again after any code change.

## 8. Connect the webhook

Meta app → **WhatsApp → Configuration → Webhook → Edit**:

- **Callback URL**: the webhook URL the deploy script printed.
- **Verify token**: the text in `secrets\wa_verify_token.txt`.
- **Verify and save**, then under **Webhook fields** subscribe to **messages**.

Your app must also be subscribed to the Messaging account, or Meta sends no message events. A new
Messaging account lists only Meta's own "WA DevX" app, so subscribe yours once:

```powershell
$token = ([IO.File]::ReadAllText("$PWD\secrets\wa_access_token.txt")).Trim()
Invoke-RestMethod -Method Post -Uri 'https://graph.facebook.com/v23.0/YOUR_MESSAGING_ACCOUNT_ID/subscribed_apps' -Headers @{ Authorization = "Bearer $token" }
```

It answers `success: True`; a `GET` on the same address lists your app.

## 9. Try it

From your phone, send to the test number:

- "Meeting with Arun tomorrow 3pm" → "Shall I do this?" with Yes / No (and any clash with what
  is already in your calendar). Tap **Yes** → a blue event tomorrow at 15:00, a ✅ and a reply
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

## Try it on your computer first (no WhatsApp)

Once steps 3, 4 and 6 are done (the Gemini key and the Calendar credentials are in `secrets\`),
you can chat with the agent in a terminal. Gemini and your calendar are real; the terminal takes
WhatsApp's place, so Meta, the deploy and the webhook are not needed:

```powershell
.\.venv\Scripts\python -m tools.local_chat
```

- Type a message as you would on WhatsApp. Answers under a reply are numbered: type `1` to tap
  the first (Yes, an answer to a question, Undo).
- `/voice C:\path\note.ogg` sends a voice note (.ogg, .opus, .mp3, .m4a or .wav, up to 1 MB).
- `/memory` shows what the agent remembers and what waits for your answer; `/quit` leaves.
- Nothing is written to the calendar until you answer yes. Memory lasts only while the chat runs.

## Later

- **New secrets** (for example a new WhatsApp token): `.\deploy\save-secrets.ps1 -Only
  wa_access_token`, then run the deploy script again with `-UpdateSecrets`. Old versions are
  destroyed so the free tier's 6 active versions are never passed.
- **Calendar stopped working** ("sign-in failed" in the logs): run the sign-in tool again and
  deploy with `-UpdateSecrets`.
- Once deployed you may delete the files in `secrets\`; you need them again only to update secrets.
- **Your own number** instead of the test number: add it in WhatsApp Manager, then deploy with
  the new `-PhoneNumberId`.
- **Costs**: check Google Cloud **Billing → Reports** after a week (should be ₹0) and WhatsApp
  Manager **Insights** (replies under 1,000 a month).
