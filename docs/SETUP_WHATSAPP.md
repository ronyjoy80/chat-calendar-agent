# Add WhatsApp

Optional. The agent works with Telegram alone ([SETUP.md](SETUP.md)). WhatsApp needs a Meta business
account, and Meta restricts a new one until it has checked the business (step 1.6). Do steps 0 to 4 of
[SETUP.md](SETUP.md) first.

## 1. The Meta app, number and token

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
3. **App settings → Basic → App secret → Show**. Copy it; step 2 asks for it.
4. A token that does not expire: <https://business.facebook.com> → **Settings → Users → System
   users → Add** (role **Employee**) → **Assign assets**:
   - your app: **Develop app**;
   - **WhatsApp accounts** → your test number's account: **Phone numbers (view only)** and
     **Messages**;
   - **Messaging accounts** → your Messaging account: **Everything**. It is the only level that
     includes sending; without it Meta refuses every reply with "(#10) You do not have WhatsApp
     granular permission for sending messages".

   Then **Generate token** → your app → expiry **Never** → permissions
   `whatsapp_business_messaging` and `whatsapp_business_management`. Copy the token; step 2 asks
   for it.
5. Once the token is saved (step 2): if your phone says the test number "is not on WhatsApp", or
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

## 2. Save WhatsApp's secrets

```powershell
.\deploy\save-secrets.ps1 -Channels whatsapp
```

It asks for each file that is still missing in `secrets\`:

| File | What you enter |
|---|---|
| `wa_app_secret.txt` | Meta app secret (step 1.3) |
| `wa_access_token.txt` | WhatsApp permanent token (step 1.4) |
| `wa_verify_token.txt` | nothing: random text is made for you |
| `allowed_senders.txt` | your WhatsApp number with country code, digits only (several: commas) |

To enter one again: `-Only wa_access_token` (or any name above without its extension).

## 3. Deploy

Both chat apps (use `-Channels whatsapp` for WhatsApp alone):

```powershell
.\deploy\deploy.ps1 -ProjectId YOUR_PROJECT_ID -Channels telegram,whatsapp -PhoneNumberId YOUR_PHONE_NUMBER_ID
```

The allow-list comes from `secrets\allowed_senders.txt` (or pass `-AllowedSenders`).

## 4. Connect the webhook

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

## Later

- **New token**: `.\deploy\save-secrets.ps1 -Only wa_access_token`, then run the deploy script again
  with `-UpdateSecrets`.
- **Your own number** instead of the test number: add it in WhatsApp Manager, then deploy with the
  new `-PhoneNumberId`.
- **Costs**: WhatsApp Manager **Insights** shows your replies (1,000 a month are free).
