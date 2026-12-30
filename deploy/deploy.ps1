<#
.SYNOPSIS
    Sets up and deploys the calendar agent on Google Cloud's free tier.

.DESCRIPTION
    Safe to run again: anything that already exists is kept. Run it from any folder.
    -Channels picks the chat apps: telegram (the default), whatsapp, or both.
    Before the first run, these files must be in the project's secrets\ folder (never in git):
      gemini_api_key.txt           Gemini key from a Google Cloud project with no billing (free tier)
      calendar_credentials.json    written by: python -m tools.calendar_authorizer <client file>
    For Telegram, written by: python -m tools.telegram_setup
      telegram_bot_token.txt       the token from @BotFather
      telegram_webhook_secret.txt  made for you; proves that a call comes from Telegram
      telegram_allowed_users.txt   Telegram user ids allowed to use the agent
    For WhatsApp, written by: deploy\save-secrets.ps1 -Channels whatsapp
      wa_app_secret.txt            Meta app > App settings > Basic > App secret
      wa_verify_token.txt          made for you; you type the same text into Meta's webhook form
      wa_access_token.txt          the permanent system-user token from Meta Business settings
      allowed_senders.txt          WhatsApp numbers allowed to use the agent (or pass -AllowedSenders)
    See docs\SETUP.md for where each one comes from.

    Names that start with wa- (such as wa-worker) date from when the agent had WhatsApp only.
    They are kept so that an existing deployment is updated instead of doubled.

.EXAMPLE
    .\deploy\deploy.ps1 -ProjectId my-agent-123
    Telegram only.

.EXAMPLE
    .\deploy\deploy.ps1 -ProjectId my-agent-123 -Channels telegram,whatsapp -PhoneNumberId 100000000000001

.EXAMPLE
    .\deploy\deploy.ps1 -ProjectId my-agent-123 -UpdateSecrets
    Uploads the secrets\ files again as new versions and destroys the old versions.
#>
param(
    [Parameter(Mandatory = $true)] [string] $ProjectId,
    [ValidateSet('telegram', 'whatsapp')] [string[]] $Channels = @('telegram'),
    # WhatsApp only: the bot number's id in Meta's API setup page.
    [string] $PhoneNumberId = '',
    # WhatsApp only, optional: without it the list is read from secrets\allowed_senders.txt, so the numbers stay
    # out of the command line and the shell history.
    [string] $AllowedSenders = '',
    [string] $Region = 'us-central1',
    [string] $CalendarId = 'primary',
    [string] $TimeZone = 'Asia/Kolkata',
    [string] $GeminiModel = 'gemini-3.5-flash-lite',
    [switch] $UpdateSecrets
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$Root = Split-Path -Parent $PSScriptRoot
$SecretsDir = Join-Path $Root 'secrets'
$Queue = 'whatsapp-messages'
# Must match Limit.TASK_MAX_ATTEMPTS in agent/constants/limits.py.
$MaxAttempts = 5
$UseTelegram = $Channels -contains 'telegram'
$UseWhatsApp = $Channels -contains 'whatsapp'
$WebhookSa = "wa-webhook-sa@$ProjectId.iam.gserviceaccount.com"
$TelegramSa = "tg-webhook-sa@$ProjectId.iam.gserviceaccount.com"
$WorkerSa = "wa-worker-sa@$ProjectId.iam.gserviceaccount.com"
$TasksSa = "wa-tasks-sa@$ProjectId.iam.gserviceaccount.com"

function Read-AllowList([string] $FileName, [string] $Pattern, [string] $Fix) {
    # Reads who may use the agent, and stops when the file is missing or is not a list of numbers.
    $path = Join-Path $SecretsDir $FileName
    if (-not (Test-Path $path)) { throw "Missing $path. $Fix" }
    $list = ([IO.File]::ReadAllText($path)).Trim()
    if ($list -notmatch $Pattern) { throw "$path must hold numbers only, separated by commas. $Fix" }
    return $list
}

# Everything below is checked before anything is changed in the project.
$phonePattern = '^\d{8,15}(,\d{8,15})*$'
if ($UseWhatsApp) {
    if (-not $PhoneNumberId) { throw 'WhatsApp needs -PhoneNumberId (Meta app > WhatsApp > API Setup).' }
    if (-not $AllowedSenders) {
        $AllowedSenders = Read-AllowList 'allowed_senders.txt' $phonePattern 'Run deploy\save-secrets.ps1 -Channels whatsapp.'
    }
    elseif ($AllowedSenders -notmatch $phonePattern) {
        throw '-AllowedSenders must be phone numbers with country code, digits only, separated by commas.'
    }
}
elseif ($PhoneNumberId -or $AllowedSenders) {
    throw '-PhoneNumberId and -AllowedSenders are for WhatsApp. Add it with -Channels whatsapp, or -Channels telegram,whatsapp.'
}
if ($UseTelegram) {
    $TelegramUsers = Read-AllowList 'telegram_allowed_users.txt' '^\d+(,\d+)*$' 'Run python -m tools.telegram_setup.'
    $Python = Join-Path $Root '.venv\Scripts\python.exe'
    if (-not (Test-Path $Python)) { throw "Missing $Python. Create the virtual environment first (docs\SETUP.md)." }
}

function Write-ProgramOutput {
    # gcloud and Python write progress and errors to stderr. With 'Stop' in force, Windows PowerShell turns
    # each stderr line into a terminating error when output is redirected (background jobs, CI),
    # so stderr lines are shown as plain text and only the exit code decides success.
    process {
        if ($_ -is [System.Management.Automation.ErrorRecord]) { Write-Host $_.ToString() } else { $_ }
    }
}

function Invoke-Gcloud {
    # Runs gcloud and stops the script when it fails (PowerShell 5.1 does not do this for programs).
    $ErrorActionPreference = 'Continue'
    & gcloud @args 2>&1 | Write-ProgramOutput
    if ($LASTEXITCODE -ne 0) { throw "gcloud $($args -join ' ') failed (exit code $LASTEXITCODE)." }
}

function Get-GcloudValue {
    # Runs a gcloud read and returns its standard output; the caller checks $LASTEXITCODE.
    $ErrorActionPreference = 'Continue'
    & gcloud @args 2>&1 | Write-ProgramOutput
}

function Test-Gcloud {
    # Returns $true when the gcloud command succeeds; used to check whether something exists.
    $ErrorActionPreference = 'Continue'
    & gcloud @args *> $null
    return ($LASTEXITCODE -eq 0)
}

function Set-TelegramWebhook([string] $Url) {
    # Gives Telegram the webhook's address and secret; the bot token stays inside the tool.
    $ErrorActionPreference = 'Continue'
    Push-Location $Root
    try { & $Python -m tools.telegram_setup --secrets $SecretsDir --webhook $Url 2>&1 | Write-ProgramOutput }
    finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw 'Telegram did not accept the webhook; the reason is above.' }
}

function Write-Step([string] $Text) {
    Write-Host ''
    Write-Host "== $Text" -ForegroundColor Cyan
}

function Write-EnvFile([string] $Path, [hashtable] $Values) {
    # YAML for --env-vars-file; written without a byte order mark, values quoted so numbers stay text.
    $lines = $Values.GetEnumerator() | Sort-Object Name | ForEach-Object { "$($_.Name): `"$($_.Value)`"" }
    [System.IO.File]::WriteAllLines($Path, [string[]] $lines)
}

Write-Step "Project $ProjectId"
Invoke-Gcloud config set project $ProjectId
$ProjectNumber = (Get-GcloudValue projects describe $ProjectId --format='value(projectNumber)')
if ($LASTEXITCODE -ne 0 -or -not $ProjectNumber) { throw "Project $ProjectId was not found or billing is not set up." }

Write-Step 'Turning on the APIs'
Invoke-Gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com `
    cloudtasks.googleapis.com firestore.googleapis.com secretmanager.googleapis.com `
    calendar-json.googleapis.com iam.googleapis.com

Write-Step 'Firestore (the free (default) database) and its 30-day clean-up of messages and memory'
if (-not (Test-Gcloud firestore databases describe '--database=(default)')) {
    Invoke-Gcloud firestore databases create --location=nam5 --type=firestore-native
}
Invoke-Gcloud firestore fields ttls update expires_at --collection-group=messages --enable-ttl
# Memory and the waiting change or question: one document per sender, gone 30 days after the last write.
Invoke-Gcloud firestore fields ttls update expires_at --collection-group=conversations --enable-ttl

Write-Step 'Service accounts (one per job, each with only what it needs)'
$accounts = [ordered]@{
    'wa-worker-sa' = 'Worker (private)'
    'wa-tasks-sa'  = 'Cloud Tasks caller of the worker'
}
$webhookAccounts = @()
if ($UseWhatsApp) {
    $accounts['wa-webhook-sa'] = 'WhatsApp webhook (public)'
    $webhookAccounts += $WebhookSa
}
if ($UseTelegram) {
    $accounts['tg-webhook-sa'] = 'Telegram webhook (public)'
    $webhookAccounts += $TelegramSa
}
foreach ($name in $accounts.Keys) {
    if (-not (Test-Gcloud iam service-accounts describe "$name@$ProjectId.iam.gserviceaccount.com")) {
        Invoke-Gcloud iam service-accounts create $name --display-name $accounts[$name]
    }
}
$projectRoles = @(
    @($WorkerSa, 'roles/datastore.user'),
    # Source deploys build on Cloud Build as the default compute account; it needs the Cloud Run builder role.
    @("$ProjectNumber-compute@developer.gserviceaccount.com", 'roles/run.builder')
)
foreach ($account in $webhookAccounts) {
    $projectRoles += , @($account, 'roles/datastore.user')
    $projectRoles += , @($account, 'roles/cloudtasks.enqueuer')
}
foreach ($binding in $projectRoles) {
    Invoke-Gcloud projects add-iam-policy-binding $ProjectId "--member=serviceAccount:$($binding[0])" `
        "--role=$($binding[1])" --condition=None --quiet | Out-Null
}
# The webhooks create tasks that carry the tasks account's identity token.
foreach ($account in $webhookAccounts) {
    Invoke-Gcloud iam service-accounts add-iam-policy-binding $TasksSa "--member=serviceAccount:$account" `
        --role=roles/iam.serviceAccountUser --quiet | Out-Null
}

Write-Step 'Secrets (Secret Manager; free up to 6 active versions: Telegram uses 4, WhatsApp 5, both 7)'
$secrets = [ordered]@{
    'gemini-api-key'              = @('gemini_api_key.txt', $WorkerSa)
    'google-calendar-credentials' = @('calendar_credentials.json', $WorkerSa)
}
$workerSecrets = @('GEMINI_API_KEY=gemini-api-key:latest', 'GOOGLE_CALENDAR_CREDENTIALS=google-calendar-credentials:latest')
if ($UseTelegram) {
    $secrets['tg-bot-token'] = @('telegram_bot_token.txt', $WorkerSa)
    $secrets['tg-webhook-secret'] = @('telegram_webhook_secret.txt', $TelegramSa)
    $workerSecrets += 'TELEGRAM_BOT_TOKEN=tg-bot-token:latest'
}
if ($UseWhatsApp) {
    $secrets['wa-app-secret'] = @('wa_app_secret.txt', $WebhookSa)
    $secrets['wa-verify-token'] = @('wa_verify_token.txt', $WebhookSa)
    $secrets['wa-access-token'] = @('wa_access_token.txt', $WorkerSa)
    $workerSecrets += 'WA_ACCESS_TOKEN=wa-access-token:latest'
}
foreach ($name in $secrets.Keys) {
    $file = Join-Path $SecretsDir $secrets[$name][0]
    $exists = Test-Gcloud secrets describe $name
    if ((-not $exists) -or $UpdateSecrets) {
        if (-not (Test-Path $file)) { throw "Missing $file. See docs\SETUP.md." }
    }
    if (-not $exists) {
        Invoke-Gcloud secrets create $name --replication-policy=automatic "--data-file=$file"
    }
    elseif ($UpdateSecrets) {
        Invoke-Gcloud secrets versions add $name "--data-file=$file"
        # Keep only the newest version, so the free tier's 6 active versions are never passed.
        $old = Get-GcloudValue secrets versions list $name --filter='state:enabled' --sort-by='~createTime' `
            --format='value(name.basename())'
        $old | Select-Object -Skip 1 | ForEach-Object { Invoke-Gcloud secrets versions destroy $_ "--secret=$name" --quiet }
    }
    Invoke-Gcloud secrets add-iam-policy-binding $name "--member=serviceAccount:$($secrets[$name][1])" `
        --role=roles/secretmanager.secretAccessor --quiet | Out-Null
}

Write-Step "Task queue $Queue"
$queueSettings = @("--location=$Region", "--max-attempts=$MaxAttempts", '--min-backoff=10s', '--max-backoff=300s',
    '--max-concurrent-dispatches=1')
# One message at a time, so a Yes and a new request from you never race on the same memory.
if (Test-Gcloud tasks queues describe $Queue "--location=$Region") {
    Invoke-Gcloud tasks queues update $Queue @queueSettings
}
else {
    Invoke-Gcloud tasks queues create $Queue @queueSettings
}

Write-Step 'Worker function (private)'
$workerEnv = Join-Path $SecretsDir 'worker.env.yaml'
$workerSettings = @{
    GCP_PROJECT  = $ProjectId
    CHANNELS     = $Channels -join ','
    CALENDAR_ID  = $CalendarId
    TIME_ZONE    = $TimeZone
    GEMINI_MODEL = $GeminiModel
    LOG_LEVEL    = 'INFO'
}
if ($UseWhatsApp) { $workerSettings['WA_PHONE_NUMBER_ID'] = $PhoneNumberId }
Write-EnvFile $workerEnv $workerSettings
Invoke-Gcloud run deploy wa-worker --source $Root --function process_task --base-image python311 `
    --region $Region --no-allow-unauthenticated --service-account $WorkerSa `
    --max-instances 1 --memory 512Mi --timeout 300 --env-vars-file $workerEnv `
    --set-secrets ($workerSecrets -join ',') --quiet
$WorkerUrl = (Get-GcloudValue run services describe wa-worker --region $Region --format='value(status.url)')
if (-not $WorkerUrl) { throw 'Could not read the worker URL.' }
Invoke-Gcloud run services add-iam-policy-binding wa-worker --region $Region "--member=serviceAccount:$TasksSa" `
    --role=roles/run.invoker --quiet | Out-Null

function Publish-Webhook([string] $Service, [string] $Function, [string] $Account, [string] $AllowSetting,
    [string] $AllowList, [string] $SecretMap) {
    # Deploys one chat app's public webhook function and returns its URL.
    $envFile = Join-Path $SecretsDir "$Service.env.yaml"
    Write-EnvFile $envFile @{
        GCP_PROJECT           = $ProjectId
        TASKS_LOCATION        = $Region
        TASKS_QUEUE           = $Queue
        WORKER_URL            = $WorkerUrl
        TASKS_SERVICE_ACCOUNT = $TasksSa
        LOG_LEVEL             = 'INFO'
        $AllowSetting         = $AllowList
    }
    Invoke-Gcloud run deploy $Service --source $Root --function $Function --base-image python311 `
        --region $Region --allow-unauthenticated --service-account $Account `
        --max-instances 1 --memory 512Mi --timeout 30 --env-vars-file $envFile `
        --set-secrets $SecretMap --quiet | Out-Host
    $url = (Get-GcloudValue run services describe $Service --region $Region --format='value(status.url)')
    if (-not $url) { throw "Could not read the URL of $Service." }
    return $url
}

if ($UseTelegram) {
    Write-Step 'Telegram webhook (public; only calls with the secret given to Telegram are accepted)'
    $TelegramUrl = Publish-Webhook 'tg-webhook' 'telegram_webhook' $TelegramSa 'TELEGRAM_ALLOWED_USERS' `
        $TelegramUsers 'TELEGRAM_WEBHOOK_SECRET=tg-webhook-secret:latest'
}
if ($UseWhatsApp) {
    Write-Step 'WhatsApp webhook (public; only Meta-signed calls are accepted)'
    $WebhookUrl = Publish-Webhook 'wa-webhook' 'whatsapp_webhook' $WebhookSa 'ALLOWED_SENDERS' `
        $AllowedSenders 'WA_APP_SECRET=wa-app-secret:latest,WA_VERIFY_TOKEN=wa-verify-token:latest'
}

Write-Step 'Image clean-up (keeps the last 2 images per function, inside the free 0.5 GB)'
Invoke-Gcloud artifacts repositories set-cleanup-policies cloud-run-source-deploy "--location=$Region" `
    "--policy=$(Join-Path $PSScriptRoot 'cleanup-policy.json')" --no-dry-run --quiet

if ($UseTelegram) {
    Write-Step 'Telling Telegram where to deliver your bot''s messages'
    Set-TelegramWebhook $TelegramUrl
}

Write-Step 'Done'
if ($UseTelegram) { Write-Host 'Telegram: open your bot, press Start and send it a message.' }
if ($UseWhatsApp) {
    Write-Host 'WhatsApp: in the Meta app, open WhatsApp > Configuration > Webhook > Edit'
    Write-Host "  Callback URL: $WebhookUrl"
    Write-Host "  Verify token: the text in $(Join-Path $SecretsDir 'wa_verify_token.txt')"
    Write-Host '  Then subscribe to the "messages" field.'
}
foreach ($left in @(@('telegram', 'tg-webhook'), @('whatsapp', 'wa-webhook'))) {
    # A chat app that is no longer in -Channels keeps its old webhook until it is deleted by hand.
    if (($Channels -notcontains $left[0]) -and (Test-Gcloud run services describe $left[1] --region $Region)) {
        Write-Host "The $($left[0]) webhook from an earlier deployment is still running, but its messages are no longer answered." -ForegroundColor Yellow
        Write-Host "  Deploy with -Channels telegram,whatsapp to keep both, or remove it: gcloud run services delete $($left[1]) --region $Region"
    }
}
