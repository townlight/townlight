#Requires -Version 7.0
<#
.SYNOPSIS
    Unit test for the strict spine health check in installed-ule-spine.ps1.

.DESCRIPTION
    portal_trust is recorded only by the portal process, so the assertion takes
    two inputs: the runtime /health payload for the six runtime scopes, and the
    fixture portal's own record for portal_trust.  Uses fake JSON:
      * all strong backends plus a signed portal record passes;
      * one department on sqlite fails and names that scope;
      * one scope still "not selected yet" fails and names that scope;
      * a missing portal record fails and names portal_trust;
      * a token-only portal record fails and names the portal backend;
      * the runtime's own pending portal_trust is ignored (it never records it).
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
            # The installed runtime never records portal_trust; it stays pending.
            portal_trust = @{ backend = 'pending'; reason = 'not selected yet' }
            publication_signing = @{ backend = 'signed'; reason = 'signed with the configured key' }
            publisher_handoff = @{ backend = 'postgres'; reason = 'handoff store installed' }
        }
    } | ConvertTo-Json -Depth 8
    $json | ConvertFrom-Json
}

function New-PortalRecord {
    param(
        [string]$Backend = 'signed',
        [string]$Reason = 'signed publication manifests are configured',
        [string]$Detail = ''
    )
    $response = @{ status = 'accepted'; sequence = 1 }
    if ($Detail) { $response = @{ detail = $Detail } }
    $json = @{
        pid = 4242
        captured_at = '2026-12-08T00:00:00+00:00'
        portal_trust = @{ backend = $Backend; reason = $Reason }
        publications = @(
            @{
                path = '/townlight/v1/publications/00000000-0000-4000-8000-000000000001/article/1/'
                status = '200 OK'
                manifest_present = $true
                portal_trust = @{ backend = $Backend; reason = $Reason }
                response = $response
            }
        )
    } | ConvertTo-Json -Depth 8
    $json | ConvertFrom-Json
}

$failures = [System.Collections.Generic.List[string]]::new()

try {
    $result = Assert-SpineHealthPayload -Payload (New-SpinePayload) -PortalRecord (New-PortalRecord)
    if ($result.passed -ne $true) { $failures.Add('all-good: did not pass.') }
    if ([string]$result.portal_trust.backend -ne 'signed') { $failures.Add("all-good: portal_trust backend was '$($result.portal_trust.backend)'.") }
} catch {
    $failures.Add("all-good: unexpected failure: $($_.Exception.Message)")
}

$caught = $null
try { Assert-SpineHealthPayload -Payload (New-SpinePayload -Library 'sqlite') -PortalRecord (New-PortalRecord) | Out-Null } catch { $caught = $_.Exception.Message }
if (-not $caught) { $failures.Add('sqlite: expected failure but none was raised.') }
elseif ($caught -notmatch 'library' -or $caught -notmatch 'sqlite') { $failures.Add("sqlite: message did not name the scope and backend: $caught") }

$caught = $null
try {
    Assert-SpineHealthPayload -Payload (New-SpinePayload -Sessions 'pending' -SessionsReason 'not selected yet') -PortalRecord (New-PortalRecord) | Out-Null
} catch { $caught = $_.Exception.Message }
if (-not $caught) { $failures.Add('pending: expected failure but none was raised.') }
elseif ($caught -notmatch 'sessions' -or $caught -notmatch 'not selected yet') { $failures.Add("pending: message did not name the scope: $caught") }

$caught = $null
try { Assert-SpineHealthPayload -Payload (New-SpinePayload) -PortalRecord $null | Out-Null } catch { $caught = $_.Exception.Message }
if (-not $caught) { $failures.Add('missing-portal: expected failure but none was raised.') }
elseif ($caught -notmatch 'portal_trust' -or $caught -notmatch 'portal-spine\.json') { $failures.Add("missing-portal: message did not name portal_trust and the missing record: $caught") }

$caught = $null
try {
    Assert-SpineHealthPayload -Payload (New-SpinePayload) -PortalRecord (New-PortalRecord -Backend 'token-only' -Reason 'trusted by bearer token only') | Out-Null
} catch { $caught = $_.Exception.Message }
if (-not $caught) { $failures.Add('token-only: expected failure but none was raised.') }
elseif ($caught -notmatch 'portal_trust' -or $caught -notmatch 'token-only') { $failures.Add("token-only: message did not name portal_trust and the backend: $caught") }

$caught = $null
try {
    Assert-SpineHealthPayload -Payload (New-SpinePayload) -PortalRecord (New-PortalRecord -Backend 'pending' -Reason 'not selected yet' -Detail 'signed manifests are misconfigured') | Out-Null
} catch { $caught = $_.Exception.Message }
if (-not $caught) { $failures.Add('pending-with-detail: expected failure but none was raised.') }
elseif ($caught -notmatch 'portal_trust' -or $caught -notmatch 'signed manifests are misconfigured') { $failures.Add("pending-with-detail: message did not carry the publication detail: $caught") }

if ($failures.Count -gt 0) {
    throw ("Spine health fixture failures:`n - " + ($failures -join "`n - "))
}
Write-Output 'Spine health fixture: all-good, sqlite fallback, not-selected-yet, missing portal record, token-only portal record, pending detail passed.'
