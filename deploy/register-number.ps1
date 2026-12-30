<#
.SYNOPSIS
    Registers the WhatsApp business number with the Cloud API, so it can send and receive messages.

.DESCRIPTION
    Needed once when Meta answers "(#133010) Account not registered" (the number's status is
    PENDING): it can happen with a new test number, and it is always needed for your own SIM.
    You choose a 6-digit PIN in the terminal (hidden while you type); it becomes the number's
    two-step verification PIN, so keep it somewhere safe. The WhatsApp token is read from
    secrets\wa_access_token.txt and sent only in the Authorization header; nothing secret is printed.

.EXAMPLE
    .\deploy\register-number.ps1 -PhoneNumberId 100000000000001
#>
param(
    [Parameter(Mandatory = $true)] [string] $PhoneNumberId
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Same Graph API version as GRAPH_VERSION in agent/constants/app.py.
$Graph = 'https://graph.facebook.com/v23.0'
$SecretsDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'secrets'
$token = ([IO.File]::ReadAllText((Join-Path $SecretsDir 'wa_access_token.txt'))).Trim()
$headers = @{ Authorization = "Bearer $token" }

function Read-Pin([string] $Prompt) {
    # Hidden input; the PIN is turned back into text only in memory.
    $secure = Read-Host -AsSecureString $Prompt
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return ([Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)).Trim() }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

function Get-MetaError($ErrorRecord) {
    # Meta's reason, from the error body when Windows PowerShell has it, else the HTTP message.
    $text = $null
    if ($ErrorRecord.ErrorDetails) { $text = $ErrorRecord.ErrorDetails.Message }
    if (-not $text -and $ErrorRecord.Exception.Response) {
        $reader = New-Object IO.StreamReader($ErrorRecord.Exception.Response.GetResponseStream())
        $text = $reader.ReadToEnd()
    }
    if ($text) {
        try { return ($text | ConvertFrom-Json).error.message } catch { return $text }
    }
    return $ErrorRecord.Exception.Message
}

function Show-Status {
    # Returns the number's platform: CLOUD_API once registered, NOT_APPLICABLE before.
    try {
        $n = Invoke-RestMethod -Uri "$Graph/$PhoneNumberId" -Headers $headers `
            -Body @{ fields = 'display_phone_number,status,platform_type' }
    }
    catch { throw "Could not read the number: $(Get-MetaError $_)" }
    Write-Host ("Number {0}: status {1}, platform {2}" -f $n.display_phone_number, $n.status, $n.platform_type)
    return $n.platform_type
}

if ((Show-Status) -eq 'CLOUD_API') {
    Write-Host 'Already registered; nothing to do.' -ForegroundColor Green
    return
}

while ($true) {
    $pin = Read-Pin 'Choose a 6-digit PIN for this number (two-step verification; keep it)'
    if ($pin -notmatch '^\d{6}$') {
        Write-Host 'The PIN must be exactly 6 digits. Try again (Ctrl+C to stop).' -ForegroundColor Yellow
        continue
    }
    if ((Read-Pin 'Type the same PIN again') -eq $pin) { break }
    Write-Host 'The two PINs differ. Try again.' -ForegroundColor Yellow
}

$body = @{ messaging_product = 'whatsapp'; pin = $pin } | ConvertTo-Json
try {
    $r = Invoke-RestMethod -Method Post -Uri "$Graph/$PhoneNumberId/register" -Headers $headers `
        -ContentType 'application/json' -Body $body
    Write-Host "Registered: $($r.success)" -ForegroundColor Green
}
catch { throw "Registering failed: $(Get-MetaError $_)" }

[void](Show-Status)
