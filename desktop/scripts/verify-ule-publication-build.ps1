#Requires -Version 7.0
<#
.SYNOPSIS
    Verify a publication-signed MSI produced by the desktop-windows-msi run
    that was dispatched with sign_for_publication=true.

.DESCRIPTION
    The build run signs the EXE before bundling, then signs the MSI, and
    uploads the SIGNED artifact with the MSI, Townlight-msi-evidence.txt and
    Townlight-signing-receipt.json.  This script proves the artifact came from
    that run, that both signatures are valid, and that the embedded EXE is the
    signed EXE named by the input hashes.  The product is never installed.

    The functions are individually callable so the negative fixture test can
    exercise them without a real certificate or a real MSI.
#>
# Parameters are non-mandatory at script scope so the fixture test can dot-source
# this file.  Invoke-UlePublicationBuildVerification enforces them when run.
[CmdletBinding()]
param(
    [long]$BuildRun,
    [ValidatePattern('^[0-9a-f]{40}$')][string]$SourceCommit,
    [ValidatePattern('^[a-f0-9]{64}$')][string]$ExpectedMsiSha256,
    [ValidatePattern('^[a-f0-9]{64}$')][string]$ExpectedExeSha256,
    [string]$SignedArtifactRoot
)
$ErrorActionPreference = 'Stop'

$script:BuildRepo = 'townlight/townlight'
$script:BuildWorkflow = 'desktop-windows-msi'
$script:SignMsiStep = 'Sign MSI (Azure Trusted Signing)'

function Assert-PublicationMsiIdentity {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$ArtifactRoot,
        [Parameter(Mandatory)][string]$ExpectedMsiSha256
    )
    if (-not (Test-Path -LiteralPath $ArtifactRoot -PathType Container)) {
        throw "Signed artifact root is absent: $ArtifactRoot"
    }
    $msis = @(Get-ChildItem -LiteralPath $ArtifactRoot -Recurse -File -Filter '*.msi')
    if ($msis.Count -ne 1) {
        throw "Signed artifact must hold exactly one MSI; found $($msis.Count)."
    }
    $msi = $msis[0]
    $msiSha = (Get-FileHash -LiteralPath $msi.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($msiSha -cne $ExpectedMsiSha256) {
        throw 'Signed MSI bytes differ from expected hash.'
    }
    $msi
}

function Assert-PublicationReceipt {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$ArtifactRoot,
        [Parameter(Mandatory)][long]$BuildRun,
        [Parameter(Mandatory)][string]$SourceCommit,
        [Parameter(Mandatory)][string]$ExpectedMsiSha256,
        [Parameter(Mandatory)][string]$ExpectedExeSha256,
        [string]$ExpectedMsiFileName
    )
    $receiptPath = Join-Path $ArtifactRoot 'Townlight-signing-receipt.json'
    if (-not (Test-Path -LiteralPath $receiptPath -PathType Leaf)) {
        throw 'Signed artifact has no Townlight-signing-receipt.json.'
    }
    $receipt = Get-Content -LiteralPath $receiptPath -Raw | ConvertFrom-Json
    if ([string]$receipt.source_commit -cne $SourceCommit) {
        throw "Signing receipt source_commit '$($receipt.source_commit)' does not match $SourceCommit."
    }
    if ([string]$receipt.workflow_run -cne [string]$BuildRun) {
        throw "Signing receipt workflow_run '$($receipt.workflow_run)' does not match build run $BuildRun."
    }
    $files = @($receipt.files)
    $msiFiles = @($files | Where-Object { [IO.Path]::GetExtension([string]$_.file) -eq '.msi' })
    $exeFiles = @($files | Where-Object { [IO.Path]::GetExtension([string]$_.file) -eq '.exe' })
    if ($msiFiles.Count -ne 1 -or $exeFiles.Count -ne 1) {
        throw 'Signing receipt must map exactly one MSI and one EXE.'
    }
    if ([string]$msiFiles[0].signed_sha256 -cne $ExpectedMsiSha256) {
        throw 'Signing receipt MSI signed_sha256 differs from expected MSI hash.'
    }
    if ([string]$exeFiles[0].signed_sha256 -cne $ExpectedExeSha256) {
        throw 'Signing receipt EXE signed_sha256 differs from expected EXE hash.'
    }
    if ($ExpectedMsiFileName -and [string]$msiFiles[0].file -cne $ExpectedMsiFileName) {
        throw 'Signing receipt MSI file name differs from the artifact MSI.'
    }
    $receipt
}

function Assert-PublicationExtractedExecutable {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$SearchRoot,
        [Parameter(Mandatory)][string]$ExpectedExeSha256
    )
    $executables = @(Get-ChildItem -LiteralPath $SearchRoot -Recurse -File -Filter 'townlight-desktop.exe')
    if ($executables.Count -ne 1) {
        throw "Expected exactly one embedded Townlight executable; found $($executables.Count)."
    }
    $exeSha = (Get-FileHash -LiteralPath $executables[0].FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($exeSha -cne $ExpectedExeSha256) {
        throw 'Embedded signed EXE bytes differ from expected hash.'
    }
    $executables[0]
}

function Assert-PublicationSignature {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Path)
    $signatureVerifier = Join-Path $PSScriptRoot 'verify-publication-signature.ps1'
    & $signatureVerifier -Path $Path
    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    if ($signature.Status -ne 'Valid') {
        throw "Publication artifact signature is not Valid: $Path"
    }
    if ($signature.SignerCertificate.Subject -notmatch '(^|,\s*)CN=Scott Converse(,|$)') {
        throw "Publication artifact signer is not CN=Scott Converse: $Path"
    }
    if (-not $signature.TimeStamperCertificate) {
        throw "Publication artifact has no timestamp certificate: $Path"
    }
    $signature
}

function Invoke-UlePublicationBuildVerification {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][long]$BuildRun,
        [Parameter(Mandatory)][string]$SourceCommit,
        [Parameter(Mandatory)][string]$ExpectedMsiSha256,
        [Parameter(Mandatory)][string]$ExpectedExeSha256,
        [Parameter(Mandatory)][string]$SignedArtifactRoot
    )
    $ErrorActionPreference = 'Stop'
    if (-not $env:RUNNER_TEMP -or -not (Test-Path -LiteralPath $env:RUNNER_TEMP -PathType Container)) {
        throw 'RUNNER_TEMP is required.'
    }

    # Reuse the build-run and compiled-input checks rather than restating them.
    $provenance = & (Join-Path $PSScriptRoot 'verify-ule-build-provenance.ps1') `
        -BuildRun $BuildRun `
        -SigningRun $BuildRun `
        -SourceCommit $SourceCommit `
        -SigningRunIsBuildRun

    $build = gh run view $BuildRun --repo $script:BuildRepo --json headBranch,status,conclusion,workflowName,event | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or
        $build.status -ne 'completed' -or
        $build.conclusion -ne 'success' -or
        $build.headBranch -ne 'main' -or
        $build.workflowName -ne $script:BuildWorkflow -or
        $build.event -ne 'workflow_dispatch') {
        throw "Build run $BuildRun does not satisfy required publication-build preconditions."
    }

    $jobs = gh run view $BuildRun --repo $script:BuildRepo --json jobs | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to read the jobs of build run $BuildRun."
    }
    $msiJob = @($jobs.jobs | Where-Object { $_.name -eq 'build Windows Local MSI' })
    if ($msiJob.Count -ne 1) {
        throw "Build run $BuildRun has no single windows-local-msi job."
    }
    $signSteps = @($msiJob[0].steps | Where-Object { $_.name -eq $script:SignMsiStep })
    if ($signSteps.Count -ne 1 -or $signSteps[0].conclusion -ne 'success') {
        throw "Build run $BuildRun did not run '$($script:SignMsiStep)' successfully; the MSI was not publication-signed."
    }

    $artifactRoot = (Resolve-Path -LiteralPath $SignedArtifactRoot).ProviderPath
    $msi = Assert-PublicationMsiIdentity -ArtifactRoot $artifactRoot -ExpectedMsiSha256 $ExpectedMsiSha256
    $null = Assert-PublicationReceipt -ArtifactRoot $artifactRoot -BuildRun $BuildRun `
        -SourceCommit $SourceCommit -ExpectedMsiSha256 $ExpectedMsiSha256 `
        -ExpectedExeSha256 $ExpectedExeSha256 -ExpectedMsiFileName $msi.Name

    $msiSignature = Assert-PublicationSignature -Path $msi.FullName

    # Administrative extraction does not register or install the product.
    # Mirror verify-ule-signed-artifact.ps1: a one-character extraction target
    # under a short GUID directory, so msiexec never sees a long or spaced TARGETDIR.
    $ownedRoot = Join-Path $env:RUNNER_TEMP ("u-" + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($ownedRoot) | Out-Null
    $administrativeRoot = Join-Path $ownedRoot 'a'
    [IO.Directory]::CreateDirectory($administrativeRoot) | Out-Null
    $extractionLog = Join-Path $ownedRoot 'administrative-extraction.log'
    $arguments = '/a "{0}" /qn TARGETDIR="{1}" /L*v "{2}"' -f $msi.FullName, $administrativeRoot, $extractionLog
    $process = Start-Process -FilePath (Join-Path $env:SystemRoot 'System32/msiexec.exe') -ArgumentList $arguments -WindowStyle Hidden -Wait -PassThru
    if ($process.ExitCode -ne 0) {
        throw "MSI administrative extraction failed: $($process.ExitCode)."
    }
    $exe = Assert-PublicationExtractedExecutable -SearchRoot $administrativeRoot -ExpectedExeSha256 $ExpectedExeSha256
    $exeSignature = Assert-PublicationSignature -Path $exe.FullName

    [pscustomobject][ordered]@{
        msi_path = $msi.FullName
        msi_sha256 = (Get-FileHash -LiteralPath $msi.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        exe_path = $exe.FullName
        exe_sha256 = (Get-FileHash -LiteralPath $exe.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        extraction_root = $ownedRoot
        build_run = $BuildRun
        source_commit = $SourceCommit
        signer = $msiSignature.SignerCertificate.Subject
        timestamp_subject = $msiSignature.TimeStamperCertificate.Subject
        exe_signer = $exeSignature.SignerCertificate.Subject
        exe_timestamp_subject = $exeSignature.TimeStamperCertificate.Subject
        provenance = $provenance
        publication_allowed = $false
    }
}

if ($MyInvocation.InvocationName -ne '.') {
    Invoke-UlePublicationBuildVerification @PSBoundParameters
}
