#Requires -Version 7.0
<#
.SYNOPSIS
    Fixture test for installed-runtime-logs.ps1.

.DESCRIPTION
    The exit run must copy the installed runtime's service logs into the
    evidence root and redact database URLs, credentials, bearer tokens and
    secret assignments.  Uses a temporary profile; the runtime configuration
    path is the repository's real one so its ``log_path`` entries are
    exercised, with a fallback profile log folder.
#>
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'installed-runtime-logs.ps1')

$root = Join-Path ([IO.Path]::GetTempPath()) ('ule-runtime-logs-fixture-' + [guid]::NewGuid().ToString('N'))
$profileRoot = Join-Path $root 'CivicSuite'
$evidenceRoot = Join-Path $root 'evidence'
$logs = Join-Path $profileRoot 'Data/logs'
[IO.Directory]::CreateDirectory($logs) | Out-Null
[IO.Directory]::CreateDirectory($evidenceRoot) | Out-Null
$configPath = Join-Path (Split-Path $PSScriptRoot -Parent) 'runtime/windows-local-runtime.json'

$failures = [System.Collections.Generic.List[string]]::new()
function Assert-True {
    param([string]$Label, [bool]$Condition)
    if (-not $Condition) { $failures.Add($Label) }
}

# A line for each pattern the redactor must cover, plus one benign line.
$logLines = @(
    'starting publisher',
    'DATABASE_URL=postgresql://townlight:s3cret@127.0.0.1:5432/townlight',
    'password=hunter2 trailing',
    'Authorization: Bearer abcdefghijklmnopqrstuvwxyz012345',
    'publisher_token=deadbeefdeadbeef'
)
[IO.File]::WriteAllLines((Join-Path $logs 'python-services.log'), $logLines)
# The meeting recorder writes its own PostgreSQL, serve and worker logs under
# Data/station; they must land in the evidence root for a failed exit run.
$stationLogs = Join-Path $profileRoot 'Data/station'
[IO.Directory]::CreateDirectory($stationLogs) | Out-Null
[IO.File]::WriteAllText((Join-Path $stationLogs 'serve.log'), "serve starting`n" + 'DATABASE_URL=postgresql://station_app:s3cret@127.0.0.1:15435/townlight_station' + "`n")
[IO.Directory]::CreateDirectory((Join-Path $profileRoot 'logs')) | Out-Null
[IO.File]::WriteAllText((Join-Path $profileRoot 'logs/extra.log'), "api_key=topsecret`n")

Copy-InstalledRuntimeLogs -ProfileRoot $profileRoot -EvidenceRoot $evidenceRoot -RuntimeConfigPath $configPath

$serviceLog = Join-Path $evidenceRoot 'runtime-logs/runtime-logs-python-services.log'
$stationLog = Join-Path $evidenceRoot 'runtime-logs/runtime-station-serve.log'
$extraLog = Join-Path $evidenceRoot 'runtime-logs/runtime-logs-extra.log'
Assert-True 'python-services log was copied' (Test-Path -LiteralPath $serviceLog -PathType Leaf)
Assert-True 'Station recorder log was copied' (Test-Path -LiteralPath $stationLog -PathType Leaf)
Assert-True 'fallback profile log folder was copied' (Test-Path -LiteralPath $extraLog -PathType Leaf)
Assert-True 'copy manifest was written' (Test-Path -LiteralPath (Join-Path $evidenceRoot 'runtime-logs-copied.json') -PathType Leaf)

if (Test-Path -LiteralPath $serviceLog -PathType Leaf) {
    $text = Get-Content -LiteralPath $serviceLog -Raw
    Assert-True 'the benign line is kept' ($text -match 'starting publisher')
    Assert-True 'the database URL is redacted' ($text -notmatch 's3cret' -and $text -match '\[REDACTED_DB_URI\]')
    Assert-True 'a password assignment is redacted' ($text -notmatch 'hunter2' -and $text -match 'password=\[REDACTED\]')
    Assert-True 'a bearer token is redacted' ($text -notmatch 'abcdefghijklmnopqrstuvwxyz012345' -and $text -match 'Bearer \[REDACTED\]')
    Assert-True 'a token assignment is redacted' ($text -notmatch 'deadbeefdeadbeef')
}
if (Test-Path -LiteralPath $stationLog -PathType Leaf) {
    $text = Get-Content -LiteralPath $stationLog -Raw
    Assert-True 'the Station log keeps its benign line' ($text -match 'serve starting')
    Assert-True 'the Station database URL is redacted' ($text -notmatch 's3cret' -and $text -match '\[REDACTED_DB_URI\]')
}
if (Test-Path -LiteralPath $extraLog -PathType Leaf) {
    Assert-True 'a key assignment is redacted' ((Get-Content -LiteralPath $extraLog -Raw) -notmatch 'topsecret')
}

$manifest = Get-Content -LiteralPath (Join-Path $evidenceRoot 'runtime-logs-copied.json') -Raw | ConvertFrom-Json
Assert-True 'the manifest lists both copied logs' (@($manifest.copied).Count -ge 2)

Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue

if ($failures.Count -gt 0) {
    throw ("Runtime log fixture failures:`n - " + ($failures -join "`n - "))
}
Write-Output 'Runtime log fixture: copy, fallback folder, and redaction patterns passed.'
