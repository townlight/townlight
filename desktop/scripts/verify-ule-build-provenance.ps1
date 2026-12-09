param(
    [long]$BuildRun,
    [long]$SigningRun,
    [ValidatePattern('^[0-9a-f]{40}$')]
    [string]$SourceCommit,
    # publication-build mode: the signed MSI comes from the build run itself,
    # so there is no separate signing run to check.
    [switch]$SigningRunIsBuildRun
)

$ErrorActionPreference = 'Stop'

$script:BuildJobName = 'build Windows Local MSI'
$script:RequiredBuildSteps = @(
    'Sign desktop executable (Azure Artifact Signing)'
    'Verify executable before packaging'
    'Sign MSI (Azure Trusted Signing)'
    'Verify signature (fail-closed - never ship unsigned)'
    'Verify packaged executable and write signing receipt'
)

$build = gh run view $BuildRun --repo townlight/townlight --json status,conclusion,headSha,headBranch,workflowName,event | ConvertFrom-Json

$buildIdentityOk = $LASTEXITCODE -eq 0 -and
    $build.status -eq 'completed' -and
    $build.headSha -eq $SourceCommit -and
    $build.workflowName -eq 'desktop-windows-msi' -and
    $build.event -eq 'workflow_dispatch'

if ($SigningRunIsBuildRun) {
    # The signed MSI comes from the build run.  The run's overall conclusion is
    # not the test: unrelated test jobs in the same run can fail.  The test is
    # that the build job itself and its signing steps succeeded.
    if (-not $buildIdentityOk -or $build.headBranch -ne 'main') {
        throw "Build run $BuildRun does not satisfy required build preconditions."
    }
    if ($SigningRun -ne $BuildRun) {
        throw 'Publication-build signing run must be the build run itself.'
    }

    $jobs = gh run view $BuildRun --repo townlight/townlight --json jobs | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to read the jobs of build run $BuildRun."
    }
    $buildJobs = @($jobs.jobs | Where-Object { $_.name -eq $script:BuildJobName })
    if ($buildJobs.Count -ne 1) {
        throw "Build run $BuildRun must have exactly one '$($script:BuildJobName)' job; found $($buildJobs.Count)."
    }
    if ($buildJobs[0].conclusion -ne 'success') {
        throw "Build run $BuildRun job '$($script:BuildJobName)' concluded '$($buildJobs[0].conclusion)', not success."
    }
    foreach ($stepName in $script:RequiredBuildSteps) {
        $steps = @($buildJobs[0].steps | Where-Object { $_.name -eq $stepName })
        if ($steps.Count -ne 1 -or $steps[0].conclusion -ne 'success') {
            throw "Build run $BuildRun did not run step '$stepName' successfully."
        }
    }
    $otherFailed = @($jobs.jobs |
        Where-Object { $_.name -ne $script:BuildJobName -and $_.conclusion -eq 'failure' } |
        ForEach-Object { $_.name })
    if ($otherFailed.Count -gt 0) {
        Write-Information ("Build run $BuildRun also has failed jobs unrelated to the signed build: " + ($otherFailed -join ', ')) -InformationAction Continue
    }
} else {
    if (-not $buildIdentityOk -or $build.conclusion -ne 'success') {
        throw "Build run $BuildRun does not satisfy required build preconditions."
    }
    $signing = gh run view $SigningRun --repo townlight/townlight --json status,conclusion,headBranch,workflowName,event | ConvertFrom-Json

    if ($LASTEXITCODE -ne 0 -or
        $signing.status -ne 'completed' -or
        $signing.conclusion -ne 'success' -or
        $signing.headBranch -ne 'main' -or
        $signing.workflowName -ne 'Sign private native payload' -or
        $signing.event -ne 'workflow_dispatch') {
        throw "Signing run $SigningRun does not satisfy required signing preconditions."
    }
}

git merge-base --is-ancestor $SourceCommit HEAD
if ($LASTEXITCODE -ne 0) {
    throw "Source commit $SourceCommit is not an ancestor of HEAD."
}

git diff --exit-code $SourceCommit HEAD -- desktop/src desktop/src-tauri desktop/runtime config installer portal
if ($LASTEXITCODE -ne 0) {
    throw "Compiled inputs differ between $SourceCommit and HEAD."
}

[pscustomobject]@{
    source_commit = $SourceCommit
    build_run = $BuildRun
    signing_run = $SigningRun
    harness_commit = (git rev-parse HEAD)
}