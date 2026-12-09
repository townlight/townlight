#Requires -Version 7.0
<#
.SYNOPSIS
    Fixture test for verify-ule-build-provenance.ps1 build-run checks.

.DESCRIPTION
    Stubs `gh` and `git` so the publication-build job/step checks and the
    private-intake run-conclusion check run without network access or a repo.
    The publication-build path must accept a run whose overall conclusion is
    failure when the signed build job and its signing steps succeeded.
#>
$ErrorActionPreference = 'Stop'

$provenance = Join-Path $PSScriptRoot 'verify-ule-build-provenance.ps1'
$sourceCommit = 'a' * 40
$buildRun = 654321

$requiredSteps = @(
    'Sign desktop executable (Azure Artifact Signing)'
    'Verify executable before packaging'
    'Sign MSI (Azure Trusted Signing)'
    'Verify signature (fail-closed - never ship unsigned)'
    'Verify packaged executable and write signing receipt'
)

function global:gh {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$GhArgs)
    $global:LASTEXITCODE = 0
    if ($GhArgs -contains 'jobs') { return $global:GhJobsJson }
    return $global:GhRunJson
}

function global:git {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$GitArgs)
    $global:LASTEXITCODE = 0
}

function New-RunJson {
    param(
        [string]$Conclusion = 'success',
        [string]$HeadSha = $sourceCommit,
        [string]$HeadBranch = 'main',
        [string]$WorkflowName = 'desktop-windows-msi',
        [string]$Event = 'workflow_dispatch',
        [string]$Status = 'completed'
    )
    @{
        status       = $Status
        conclusion   = $Conclusion
        headSha      = $HeadSha
        headBranch   = $HeadBranch
        workflowName = $WorkflowName
        event        = $Event
    } | ConvertTo-Json
}

function New-JobsJson {
    param(
        [string]$BuildConclusion = 'success',
        [string]$SkippedStep
    )
    $steps = foreach ($step in $requiredSteps) {
        $conclusion = if ($step -eq $SkippedStep) { 'skipped' } else { 'success' }
        @{ name = $step; conclusion = $conclusion }
    }
    @{
        jobs = @(
            @{ name = 'build Windows Local MSI'; conclusion = $BuildConclusion; steps = @($steps) }
            @{ name = 'Signed installed maintenance (community)'; conclusion = 'failure'; steps = @() }
            @{ name = 'Signed installed maintenance (fresh)'; conclusion = 'failure'; steps = @() }
        )
    } | ConvertTo-Json -Depth 6
}

function Invoke-Provenance {
    param([switch]$SigningRunIsBuildRun)
    $arguments = @{
        BuildRun     = $buildRun
        SigningRun   = $(if ($SigningRunIsBuildRun) { $buildRun } else { 111111 })
        SourceCommit = $sourceCommit
    }
    if ($SigningRunIsBuildRun) { $arguments.SigningRunIsBuildRun = $true }
    & $provenance @arguments
}

$failures = [System.Collections.Generic.List[string]]::new()
function Assert-Caught {
    param([string]$Label, [scriptblock]$Action, [string]$Pattern)
    $caught = $null
    try { & $Action | Out-Null } catch { $caught = $_.Exception.Message }
    if (-not $caught) { $failures.Add("${Label}: expected failure but none was raised"); return }
    if ($caught -notmatch $Pattern) { $failures.Add("${Label}: failure did not match '${Pattern}': $caught") }
}

try {
    # --- publication-build: run failed overall, signed build job passed ------
    $global:GhRunJson = New-RunJson -Conclusion 'failure'
    $global:GhJobsJson = New-JobsJson
    $output = & { Invoke-Provenance -SigningRunIsBuildRun } 6>&1
    if ($failures.Count -eq 0 -and -not ($output | Out-String) -match 'Signed installed maintenance \(community\)') {
        $failures.Add('run-failure-job-success: other failed jobs were not reported.')
    }
    if ($failures.Count -eq 0 -and -not ($output | Out-String) -match 'harness_commit|source_commit') {
        $failures.Add('run-failure-job-success: provenance did not return its object.')
    }

    # --- publication-build: signed build job itself failed ------------------
    $global:GhRunJson = New-RunJson -Conclusion 'failure'
    $global:GhJobsJson = New-JobsJson -BuildConclusion 'failure'
    Assert-Caught 'build-job-failure' { Invoke-Provenance -SigningRunIsBuildRun } "job 'build Windows Local MSI' concluded 'failure'"

    # --- publication-build: a signing step was skipped ----------------------
    $global:GhRunJson = New-RunJson -Conclusion 'failure'
    $global:GhJobsJson = New-JobsJson -SkippedStep 'Sign MSI (Azure Trusted Signing)'
    Assert-Caught 'signing-step-skipped' { Invoke-Provenance -SigningRunIsBuildRun } "did not run step 'Sign MSI \(Azure Trusted Signing\)' successfully"

    # --- private-intake: run failure still fails ----------------------------
    $global:GhRunJson = New-RunJson -Conclusion 'failure'
    $global:GhJobsJson = New-JobsJson
    Assert-Caught 'private-intake-run-failure' { Invoke-Provenance } 'build preconditions'

    if ($failures.Count -gt 0) {
        throw ("Build-provenance fixture failures:`n - " + ($failures -join "`n - "))
    }
    Write-Output 'Build-provenance fixture: run-failure-job-success, build-job-failure, signing-step-skipped, private-intake-run-failure passed.'
} finally {
    Remove-Item Function:\gh -ErrorAction SilentlyContinue
    Remove-Item Function:\git -ErrorAction SilentlyContinue
}
