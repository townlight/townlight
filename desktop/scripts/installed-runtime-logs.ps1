#Requires -Version 7.0
<#
.SYNOPSIS
    Copy the installed runtime's service logs into the exit-run evidence root.

.DESCRIPTION
    The ULE exit run must leave the installed app's own service logs behind even
    when acceptance fails, before the product is uninstalled.  The log folders
    come from the runtime profile's ``log_path`` entries in
    ``desktop/runtime/windows-local-runtime.json`` (``{data_dir}`` and
    ``{local_app_data}`` are resolved from the installed profile), with the
    known profile log folders as a fallback.

    Every line is redacted with the same patterns the Windows MSI workflow uses
    for its redacted diagnostics, plus bearer tokens and secret/token/key
    assignments, because runtime logs can contain a database URL.

    The functions are dot-sourced by test-installed-maintenance.ps1 and by the
    unit test.
#>

function ConvertTo-RedactedLogLine {
    [CmdletBinding()]
    param([AllowEmptyString()][string]$Line)
    $text = $Line
    $text = $text -replace '(?i)\b(?:postgres(?:ql)?(?:\+[a-z0-9_]+)?|mysql|mssql|mongodb(?:\+srv)?|redis)://[^\s''"]+', '[REDACTED_DB_URI]'
    $text = $text -replace '(?i)(\b(?:password|passwd|pwd)\s*[=:]\s*)[^\s;,''"]+', '$1[REDACTED]'
    $text = $text -replace '(?i)(\b(?:db_?uri|database_?url|postgres_?url|pgurl)\s*[=:]\s*)(?!\[REDACTED)[^\s;,''"]+', '$1[REDACTED]'
    $text = $text -replace '(?i)(\bbearer\s+)[A-Za-z0-9._~+/-]{20,}=*', '$1[REDACTED]'
    $text = $text -replace '(?i)(\b[A-Za-z0-9_-]*(?:token|secret|api[_-]?key|private[_-]?key)\s*[=:]\s*)(?!\[REDACTED)[^\s;,''"]+', '$1[REDACTED]'
    return $text
}

function Copy-RedactedLog {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$Source,
        [Parameter(Mandatory)][string]$Destination,
        [int]$Tail = 5000
    )
    Get-Content -LiteralPath $Source -Tail $Tail -ErrorAction Stop |
        ForEach-Object { ConvertTo-RedactedLogLine -Line $_ } |
        Set-Content -LiteralPath $Destination -Encoding utf8 -ErrorAction Stop
}

function Copy-InstalledRuntimeLogs {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$ProfileRoot,
        [Parameter(Mandatory)][string]$EvidenceRoot,
        [string]$RuntimeConfigPath,
        [int]$Tail = 5000
    )
    if (-not $RuntimeConfigPath) {
        $RuntimeConfigPath = Join-Path (Split-Path -Parent $PSScriptRoot) 'runtime/windows-local-runtime.json'
    }
    $destination = Join-Path $EvidenceRoot 'runtime-logs'
    New-Item -ItemType Directory -Force -Path $destination | Out-Null
    $folders = [System.Collections.Generic.List[string]]::new()
    if (Test-Path -LiteralPath $RuntimeConfigPath -PathType Leaf) {
        try {
            $config = Get-Content -LiteralPath $RuntimeConfigPath -Raw -ErrorAction Stop | ConvertFrom-Json
            foreach ($service in @($config.services)) {
                $logPath = [string]$service.log_path
                if ([string]::IsNullOrWhiteSpace($logPath)) { continue }
                $resolved = $logPath.Replace('{data_dir}', (Join-Path $ProfileRoot 'Data')).Replace('{local_app_data}', $env:LOCALAPPDATA)
                $folder = Split-Path -Parent $resolved
                if ($folder -and -not $folders.Contains($folder)) { $folders.Add($folder) }
            }
        } catch {
            Write-Warning "Runtime log configuration could not be read: $($_.Exception.Message)"
        }
    }
    # The meeting recorder keeps its private PostgreSQL, serve and worker logs
    # beside its settings under Data/station (see Station setup_windows.py
    # provision: "Review its private PostgreSQL, serve and worker logs").
    foreach ($fallback in @((Join-Path $ProfileRoot 'Data/logs'), (Join-Path $ProfileRoot 'Data/station'), (Join-Path $ProfileRoot 'logs'))) {
        if (-not $folders.Contains($fallback)) { $folders.Add($fallback) }
    }
    $copied = [System.Collections.Generic.List[string]]::new()
    $skipped = [System.Collections.Generic.List[string]]::new()
    foreach ($folder in $folders) {
        if (-not (Test-Path -LiteralPath $folder -PathType Container)) {
            $skipped.Add($folder)
            continue
        }
        $leaf = Split-Path -Leaf $folder
        foreach ($file in @(Get-ChildItem -LiteralPath $folder -Filter '*.log' -File -ErrorAction SilentlyContinue)) {
            try {
                $target = Join-Path $destination ('runtime-' + $leaf + '-' + $file.Name)
                Copy-RedactedLog -Source $file.FullName -Destination $target -Tail $Tail
                $copied.Add($file.FullName)
            } catch {
                Write-Warning "Runtime log copy failed for $($file.FullName): $($_.Exception.Message)"
            }
        }
    }
    [ordered]@{
        copied = @($copied)
        missing_folders = @($skipped)
        at = [DateTime]::UtcNow.ToString('o')
    } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $EvidenceRoot 'runtime-logs-copied.json') -Encoding utf8
}
