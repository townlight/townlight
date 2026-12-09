#Requires -Version 7.0
<#
.SYNOPSIS
    Unit test for the strict spine health check in installed-ule-spine.ps1.

.DESCRIPTION
    Uses fake /health JSON:
      * all strong backends passes;
      * one department on sqlite fails and names that scope;
      * one scope still "not selected yet" fails and names that scope.
#>
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'installed-ule-spine.ps1')

function New-SpinePayload {
    param(
        [string]$Library = 'postgres',
        [string]$Sessions = 'durable',
        [string]$SessionsReason = "Townlight Core's PostgreSQL StaffSessionStore is available"
    )
    $json = @{
        status = 'ok'
        spine = @{
            strict = $true
            departments = @{
                library = @{ backend = $Library; reason = 'store is installed' }
                elections = @{ backend = 'postgres'; reason = 'store is installed' }
                utilities = @{ backend = 'postgres'; reason = 'store is installed' }
            }
            sessions = @{ backend = $Sessions; reason = $SessionsReason }
            portal_trust = @{ backend = 'signed'; reason = 'signed manifests configured' }
            publication_signing = @{ backend = 'signed'; reason = 'signed with the configured key' }
            publisher_handoff = @{ backend = 'postgres'; reason = 'handoff store installed' }
        }
    } | ConvertTo-Json -Depth 8
    $json | ConvertFrom-Json
}

$failures = [System.Collections.Generic.List[string]]::new()

try {
    $result = Assert-SpineHealthPayload -Payload (New-SpinePayload)
    if ($result.passed -ne $true) { $failures.Add('all-good: did not pass.') }
} catch {
    $failures.Add("all-good: unexpected failure: $($_.Exception.Message)")
}

$caught = $null
try { Assert-SpineHealthPayload -Payload (New-SpinePayload -Library 'sqlite') | Out-Null } catch { $caught = $_.Exception.Message }
if (-not $caught) { $failures.Add('sqlite: expected failure but none was raised.') }
elseif ($caught -notmatch 'library' -or $caught -notmatch 'sqlite') { $failures.Add("sqlite: message did not name the scope and backend: $caught") }

$caught = $null
try {
    Assert-SpineHealthPayload -Payload (New-SpinePayload -Sessions 'pending' -SessionsReason 'not selected yet') | Out-Null
} catch { $caught = $_.Exception.Message }
if (-not $caught) { $failures.Add('pending: expected failure but none was raised.') }
elseif ($caught -notmatch 'sessions' -or $caught -notmatch 'not selected yet') { $failures.Add("pending: message did not name the scope: $caught") }

if ($failures.Count -gt 0) {
    throw ("Spine health fixture failures:`n - " + ($failures -join "`n - "))
}
Write-Output 'Spine health fixture: all-good, sqlite fallback, not-selected-yet passed.'
