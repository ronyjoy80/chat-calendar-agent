<#
.SYNOPSIS
    Asks for the agent's secrets and settings in the terminal and saves them in the secrets\ folder.

.DESCRIPTION
    Typed or pasted secrets are hidden while you enter them and are never printed; the script shows
    only the file name and its length. Files are written as UTF-8 without a trailing newline.
    secrets\ is ignored by git and by the Cloud Run upload; deploy.ps1 copies the files into
    Google Secret Manager. Pasting: right-click or Ctrl+Shift+V in most terminals.

    By default it asks only for the files that are missing. Use -Only to (re)enter some of them.
    WhatsApp's are asked for only with -Channels whatsapp. Telegram has its own set-up:
    python -m tools.telegram_setup

.EXAMPLE
    .\deploy\save-secrets.ps1
    Asks for the missing files that every deployment needs.

.EXAMPLE
    .\deploy\save-secrets.ps1 -Channels whatsapp
    Asks for WhatsApp's missing files too.

.EXAMPLE
    .\deploy\save-secrets.ps1 -Only wa_access_token, allowed_senders
    Asks again for the WhatsApp token and the allow-list, even if they exist.
#>
param(
    [ValidateSet('wa_app_secret', 'wa_access_token', 'wa_verify_token', 'gemini_api_key', 'allowed_senders', 'client_secret')]
    [string[]] $Only = @(),
    [ValidateSet('telegram', 'whatsapp')] [string[]] $Channels = @('telegram')
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$SecretsDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'secrets'
New-Item -ItemType Directory -Force $SecretsDir | Out-Null

function Read-Hidden([string] $Prompt) {
    # Read-Host -AsSecureString hides the input; the value is turned back into text only in memory.
    $secure = Read-Host -AsSecureString $Prompt
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return ([Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)).Trim() }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

function Save-Text([string] $FileName, [string] $Value) {
    $path = Join-Path $SecretsDir $FileName
    [IO.File]::WriteAllText($path, $Value)
    Write-Host ("Saved secrets\{0} ({1} characters)" -f $FileName, $Value.Length) -ForegroundColor Green
}

function Test-Wanted([string] $Key, [string] $FileName) {
    # Asked for when named in -Only, or, without -Only, when the file is missing and its chat app is used.
    if ($Only.Count -gt 0) { return ($Only -contains $Key) }
    $whatsAppOnly = @('wa_app_secret', 'wa_access_token', 'wa_verify_token', 'allowed_senders')
    if (($whatsAppOnly -contains $Key) -and ($Channels -notcontains 'whatsapp')) { return $false }
    return -not (Test-Path (Join-Path $SecretsDir $FileName))
}

function Read-SingleToken([string] $Prompt) {
    # Secrets and tokens are one word; a space or line break means something else was pasted.
    while ($true) {
        $value = Read-Hidden $Prompt
        if ($value -and $value -notmatch '\s') { return $value }
        Write-Host 'Empty, or has spaces or line breaks. Try again (Ctrl+C to stop).' -ForegroundColor Yellow
    }
}

$asked = 0

if (Test-Wanted 'wa_app_secret' 'wa_app_secret.txt') {
    Save-Text 'wa_app_secret.txt' (Read-SingleToken 'Meta app secret (App settings > Basic > App secret)')
    $asked++
}

if (Test-Wanted 'wa_access_token' 'wa_access_token.txt') {
    Save-Text 'wa_access_token.txt' (Read-SingleToken 'WhatsApp permanent token (system user > Generate token)')
    $asked++
}

if (Test-Wanted 'gemini_api_key' 'gemini_api_key.txt') {
    Save-Text 'gemini_api_key.txt' (Read-SingleToken 'Gemini API key')
    $asked++
}

if (Test-Wanted 'wa_verify_token' 'wa_verify_token.txt') {
    # Any long random text works; Meta's webhook form gets the same text.
    Save-Text 'wa_verify_token.txt' ([guid]::NewGuid().ToString('N'))
    $asked++
}

if (Test-Wanted 'allowed_senders' 'allowed_senders.txt') {
    while ($true) {
        $raw = Read-Host 'WhatsApp numbers allowed to use the agent, with country code, digits only (several: separate with commas)'
        $numbers = @($raw -split ',' | ForEach-Object { ($_ -replace '[\s+\-]', '') } | Where-Object { $_ })
        $bad = @($numbers | Where-Object { $_ -notmatch '^\d{8,15}$' })
        if ($numbers.Count -gt 0 -and $bad.Count -eq 0) { break }
        Write-Host 'Use digits with the country code, for example 91 followed by the 10-digit number.' -ForegroundColor Yellow
    }
    Save-Text 'allowed_senders.txt' ($numbers -join ',')
    Write-Host ("  {0} number(s) on the allow-list" -f $numbers.Count)
    $asked++
}

if (Test-Wanted 'client_secret' 'client_secret.json') {
    # For when the console's "Download JSON" is not available: the same file, built from the two values.
    $clientId = (Read-Host 'Google OAuth client ID (ends with .apps.googleusercontent.com)').Trim()
    $clientSecret = Read-SingleToken 'Google OAuth client secret'
    $client = [ordered]@{
        installed = [ordered]@{
            client_id     = $clientId
            client_secret = $clientSecret
            auth_uri      = 'https://accounts.google.com/o/oauth2/auth'
            token_uri     = 'https://oauth2.googleapis.com/token'
            redirect_uris = @('http://localhost')
        }
    }
    Save-Text 'client_secret.json' ($client | ConvertTo-Json -Depth 4)
    $asked++
}

if ($asked -eq 0) {
    Write-Host 'Nothing is missing in secrets\. Use -Only <name> to enter one again.'
}
