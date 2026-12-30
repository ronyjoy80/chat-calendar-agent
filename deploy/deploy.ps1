<#
.SYNOPSIS
    Sets up and deploys the WhatsApp calendar agent on Google Cloud's free tier.

.DESCRIPTION
    Safe to run again: anything that already exists is kept. Run it from any folder.
    Before the first run, put these files in the project's secrets\ folder (never in git);
    deploy\save-secrets.ps1 asks for them in the terminal:
      wa_app_secret.txt          Meta app > App settings > Basic > App secret
      wa_verify_token.txt        any long random text; you type the same text into Meta's webhook form
      wa_access_token.txt        the permanent system-user token from Meta Business settings
      gemini_api_key.txt         Gemini key from a Google Cloud project with no billing (free tier)
      allowed_senders.txt        WhatsApp numbers allowed to use the agent (or pass -AllowedSenders)
      calendar_credentials.json  written by: python -m tools.calendar_authorizer <client file>
    See docs\SETUP.md for where each one comes from.

.EXAMPLE
    .\deploy\deploy.ps1 -ProjectId my-agent-123 -PhoneNumberId 100000000000001
    Reads the allow-list from secrets\allowed_senders.txt.

.EXAMPLE
    .\deploy\deploy.ps1 -ProjectId my-agent-123 -PhoneNumberId 100000000000001 -AllowedSenders "919800000001"

.EXAMPLE
    .\deploy\deploy.ps1 -ProjectId my-agent-123 -PhoneNumberId 100000000000001 -UpdateSecrets
    Uploads the secrets\ files again as new versions and destroys the old versions.
#>
param(
    [Parameter(Mandatory = $true)] [string] $ProjectId,
    [Parameter(Mandatory = $true)] [string] $PhoneNumberId,
    # Optional: without it the list is read from secrets\allowed_senders.txt, so the numbers stay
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
$WebhookSa = "wa-webhook-sa@$ProjectId.iam.gserviceaccount.com"
$WorkerSa = "wa-worker-sa@$ProjectId.iam.gserviceaccount.com"
$TasksSa = "wa-tasks-sa@$ProjectId.iam.gserviceaccount.com"

# The allow-list: -AllowedSenders when given, else secrets\allowed_senders.txt (written by
# save-secrets.ps1). Checked before anything is changed in the project.
if (-not $AllowedSenders) {
    $sendersFile = Join-Path $SecretsDir 'allowed_senders.txt'
    if (-not (Test-Path $sendersFile)) {
        throw "No allow-list: pass -AllowedSenders or run deploy\save-secrets.ps1 to write $sendersFile."
    }
    $AllowedSenders = ([IO.File]::ReadAllText($sendersFile)).Trim()
}
if ($AllowedSenders -notmatch '^\d{8,15}(,\d{8,15})*$') {
    throw 'The allow-list must be phone numbers with country code, digits only, separated by commas.'
}

function Write-GcloudOutput {
    # gcloud writes progress and errors to stderr. With 'Stop' in force, Windows PowerShell turns
    # each stderr line into a terminating error when output is redirected (background jobs, CI),
    # so stderr lines are shown as plain text and only the exit code decides success.
    process {
        if ($_ -is [System.Management.Automation.ErrorRecord]) { Write-Host $_.ToString() } else { $_ }
    }
}

function Invoke-Gcloud {
    # Runs gcloud and stops the script when it fails (PowerShell 5.1 does not do this for programs).
    $ErrorActionPreference = 'Continue'
    & gcloud @args 2>&1 | Write-GcloudOutput
    if ($LASTEXITCODE -ne 0) { throw "gcloud $($args -join ' ') failed (exit code $LASTEXITCODE)." }
}

function Get-GcloudValue {
    # Runs a gcloud read and returns its standard output; the caller checks $LASTEXITCODE.
    $ErrorActionPreference = 'Continue'
    & gcloud @args 2>&1 | Write-GcloudOutput
}

function Test-Gcloud {
    # Returns $true when the gcloud command succeeds; used to check whether something exists.
    $ErrorActionPreference = 'Continue'
    & gcloud @args *> $null
    return ($LASTEXITCODE -eq 0)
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
    'wa-webhook-sa' = 'WhatsApp webhook (public)'
    'wa-worker-sa'  = 'WhatsApp worker (private)'
    'wa-tasks-sa'   = 'Cloud Tasks caller of the worker'
}
foreach ($name in $accounts.Keys) {
    if (-not (Test-Gcloud iam service-accounts describe "$name@$ProjectId.iam.gserviceaccount.com")) {
        Invoke-Gcloud iam service-accounts create $name --display-name $accounts[$name]
    }
}
$projectRoles = @(
    @($WebhookSa, 'roles/datastore.user'),
    @($WebhookSa, 'roles/cloudtasks.enqueuer'),
    @($WorkerSa, 'roles/datastore.user'),
    # Source deploys build on Cloud Build as the default compute account; it needs the Cloud Run builder role.
    @("$ProjectNumber-compute@developer.gserviceaccount.com", 'roles/run.builder')
)
foreach ($binding in $projectRoles) {
    Invoke-Gcloud projects add-iam-policy-binding $ProjectId "--member=serviceAccount:$($binding[0])" `
        "--role=$($binding[1])" --condition=None --quiet | Out-Null
}
# The webhook creates tasks that carry the tasks account's identity token.
Invoke-Gcloud iam service-accounts add-iam-policy-binding $TasksSa "--member=serviceAccount:$WebhookSa" `
    --role=roles/iam.serviceAccountUser --quiet | Out-Null

Write-Step 'Secrets (Secret Manager; the free tier allows 6 active versions, this uses 5)'
$secrets = [ordered]@{
    'wa-app-secret'               = @('wa_app_secret.txt', $WebhookSa)
    'wa-verify-token'             = @('wa_verify_token.txt', $WebhookSa)
    'wa-access-token'             = @('wa_access_token.txt', $WorkerSa)
    'gemini-api-key'              = @('gemini_api_key.txt', $WorkerSa)
    'google-calendar-credentials' = @('calendar_credentials.json', $WorkerSa)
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
Write-EnvFile $workerEnv @{
    GCP_PROJECT        = $ProjectId
    WA_PHONE_NUMBER_ID = $PhoneNumberId
    CALENDAR_ID        = $CalendarId
    TIME_ZONE          = $TimeZone
    GEMINI_MODEL       = $GeminiModel
    LOG_LEVEL          = 'INFO'
}
Invoke-Gcloud run deploy wa-worker --source $Root --function process_task --base-image python311 `
    --region $Region --no-allow-unauthenticated --service-account $WorkerSa `
    --max-instances 1 --memory 512Mi --timeout 300 --env-vars-file $workerEnv `
    --set-secrets 'WA_ACCESS_TOKEN=wa-access-token:latest,GEMINI_API_KEY=gemini-api-key:latest,GOOGLE_CALENDAR_CREDENTIALS=google-calendar-credentials:latest' `
    --quiet
$WorkerUrl = (Get-GcloudValue run services describe wa-worker --region $Region --format='value(status.url)')
if (-not $WorkerUrl) { throw 'Could not read the worker URL.' }
Invoke-Gcloud run services add-iam-policy-binding wa-worker --region $Region "--member=serviceAccount:$TasksSa" `
    --role=roles/run.invoker --quiet | Out-Null

Write-Step 'Webhook function (public; only Meta-signed calls are accepted)'
$webhookEnv = Join-Path $SecretsDir 'webhook.env.yaml'
Write-EnvFile $webhookEnv @{
    GCP_PROJECT           = $ProjectId
    TASKS_LOCATION        = $Region
    TASKS_QUEUE           = $Queue
    WORKER_URL            = $WorkerUrl
    TASKS_SERVICE_ACCOUNT = $TasksSa
    ALLOWED_SENDERS       = $AllowedSenders
    LOG_LEVEL             = 'INFO'
}
Invoke-Gcloud run deploy wa-webhook --source $Root --function whatsapp_webhook --base-image python311 `
    --region $Region --allow-unauthenticated --service-account $WebhookSa `
    --max-instances 1 --memory 512Mi --timeout 30 --env-vars-file $webhookEnv `
    --set-secrets 'WA_APP_SECRET=wa-app-secret:latest,WA_VERIFY_TOKEN=wa-verify-token:latest' `
    --quiet
$WebhookUrl = (Get-GcloudValue run services describe wa-webhook --region $Region --format='value(status.url)')
if (-not $WebhookUrl) { throw 'Could not read the webhook URL.' }

Write-Step 'Image clean-up (keeps the last 2 images per function, inside the free 0.5 GB)'
Invoke-Gcloud artifacts repositories set-cleanup-policies cloud-run-source-deploy "--location=$Region" `
    "--policy=$(Join-Path $PSScriptRoot 'cleanup-policy.json')" --no-dry-run --quiet

Write-Step 'Done'
Write-Host "Webhook URL: $WebhookUrl"
Write-Host 'In the Meta app: WhatsApp > Configuration > Webhook > Edit'
Write-Host "  Callback URL: $WebhookUrl"
Write-Host "  Verify token: the text in $(Join-Path $SecretsDir 'wa_verify_token.txt')"
Write-Host '  Then subscribe to the "messages" field.'
