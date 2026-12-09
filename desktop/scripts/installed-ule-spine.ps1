#Requires -Version 7.0
<#
.SYNOPSIS
    Read the installed runtime's /health spine record and enforce the strict
    spine requirement for the ULE exit run.

.DESCRIPTION
    The bundled runtime listens on http://127.0.0.1:15480/health (see
    desktop/runtime/windows-local-runtime.json).  The spine field comes from
    townlight_runtime.spine_status.status().  A scope that never selected a
    backend reports {"backend":"pending","reason":"not selected yet"} and must
    fail the run by name.

    ``portal_trust`` is the exception: it is recorded only inside the portal
    process, never in the installed runtime, so it is supplied separately from
    the fixture portal's own record (portal-spine.json) and a missing record
    fails the run.

    The functions are dot-sourced by test-installed-maintenance.ps1 and by the
    unit test.
#>

function Get-InstalledSpineHealth {
    [CmdletBinding()]
    param(
        [string]$Uri = 'http://127.0.0.1:15480/health',
        [int]$TimeoutSeconds = 120
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $lastError = 'no response'
    while ((Get-Date) -lt $deadline) {
        try {
            # The endpoint answers 503 while the runtime is degraded, but the
            # spine record is still in the body.  Do not treat that as a failure
            # to read: Assert-SpineHealthPayload judges the record itself.
            $response = Invoke-WebRequest -Uri $Uri -UseBasicParsing -SkipHttpErrorCheck -TimeoutSec 5
            $payload = $response.Content | ConvertFrom-Json
            if ($null -ne $payload.spine) { return $payload }
            $lastError = 'health payload has no spine field'
        } catch {
            $lastError = $_.Exception.Message
        }
        Start-Sleep -Seconds 2
    }
    throw "Installed runtime /health at $Uri did not return a spine record within $TimeoutSeconds seconds: $lastError"
}

function Assert-SpineHealthPayload {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]$Payload,
        $PortalRecord
    )
    $spine = $Payload.spine
    if ($null -eq $spine) {
        throw 'Runtime /health payload has no spine field.'
    }
    if ($spine.strict -ne $true) {
        throw 'Runtime spine.strict is not true; TOWNLIGHT_SPINE_STRICT=1 did not reach the runtime.'
    }

    # Every runtime-owned scope.  portal_trust is recorded only by the portal
    # process, so it is checked from its own record below, not from /health.
    $expected = [ordered]@{
        'library'             = 'postgres'
        'elections'           = 'postgres'
        'utilities'           = 'postgres'
        'sessions'            = 'durable'
        'publication_signing' = 'signed'
        'publisher_handoff'   = 'postgres'
    }

    $entries = @{}
    foreach ($name in @('library', 'elections', 'utilities')) {
        $entries[$name] = $spine.departments.$name
    }
    foreach ($name in @('sessions', 'publication_signing', 'publisher_handoff')) {
        $entries[$name] = $spine.$name
    }

    $failures = [System.Collections.Generic.List[string]]::new()
    foreach ($name in $expected.Keys) {
        $entry = $entries[$name]
        if ($null -eq $entry) {
            $failures.Add("$name is missing from the spine record")
            continue
        }
        $backend = [string]$entry.backend
        $reason = [string]$entry.reason
        if ($backend -eq 'pending' -or $reason -eq 'not selected yet') {
            $failures.Add("$name is still not selected yet")
            continue
        }
        if ($backend -cne $expected[$name]) {
            $failures.Add("$name uses backend '$backend', expected '$($expected[$name])'")
        }
    }

    $portalTrust = $null
    if ($null -eq $PortalRecord) {
        $failures.Add('portal_trust is missing: the fixture portal recorded no portal_trust result (portal-spine.json was absent)')
    } else {
        $portalTrust = $PortalRecord.portal_trust
        if ($null -eq $portalTrust) {
            $failures.Add('portal_trust is missing from the fixture portal record')
        } else {
            $portalBackend = [string]$portalTrust.backend
            if ($portalBackend -ne 'signed') {
                $reason = [string]$portalTrust.reason
                $lastDetail = ''
                $publications = @($PortalRecord.publications)
                if ($publications.Count -gt 0 -and $publications[-1].response -and $publications[-1].response.detail) {
                    $lastDetail = "; last publication response: $($publications[-1].response.detail)"
                }
                $failures.Add("portal_trust uses backend '$portalBackend' in the portal process, expected 'signed'$(if ($reason) { ": $reason" })$lastDetail")
            }
        }
    }

    if ($failures.Count -gt 0) {
        throw ('Strict spine health failed: ' + ($failures -join '; ') + '.')
    }

    [pscustomobject][ordered]@{
        passed = $true
        strict = $true
        scopes = $expected
        portal_trust = [ordered]@{
            backend = [string]$portalTrust.backend
            reason = [string]$portalTrust.reason
            source = 'fixture portal process record'
        }
    }
}
