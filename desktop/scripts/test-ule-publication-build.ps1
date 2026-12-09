#Requires -Version 7.0
<#
.SYNOPSIS
    Negative and positive fixture test for verify-ule-publication-build.ps1.

.DESCRIPTION
    Exercises the identity, receipt and extracted-executable checks against
    fake artifact folders.  Signature verification needs a real certificate and
    is not claimed here; the existing signed-artifact fixture test has the same
    limit.
#>
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'verify-ule-publication-build.ps1')

$root = Join-Path ([IO.Path]::GetTempPath()) ('ule-publication-fixture-' + [guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($root) | Out-Null
$sourceCommit = 'a' * 40
$buildRun = 123456
$msiSha = 'b' * 64
$exeSha = 'c' * 64

function New-Fixture {
    param([string]$Name)
    $path = Join-Path $root $Name
    [IO.Directory]::CreateDirectory($path) | Out-Null
    $path
}

function Write-Receipt {
    param([string]$Root, [string]$SourceCommit, [string]$MsiSha, [string]$ExeSha)
    $receipt = [ordered]@{
        schema_version = 1
        source_commit = $SourceCommit
        workflow_run = [string]$buildRun
        files = @(
            [ordered]@{ file = 'Townlight.msi'; signed_sha256 = $MsiSha },
            [ordered]@{ file = 'townlight-desktop.exe'; signed_sha256 = $ExeSha }
        )
    }
    $receipt | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $Root 'Townlight-signing-receipt.json') -Encoding utf8
}

function Set-Hash {
    param([string]$Path, [string]$Hash)
    # A file whose SHA-256 equals $Hash cannot be forged cheaply, so the fixture
    # stores the expected hash next to the file and the identity check is
    # exercised with a hash the fixture computes for that same content.
    [IO.File]::WriteAllText($Path, "fixture bytes for $Hash")
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

$failures = [System.Collections.Generic.List[string]]::new()
function Assert-Caught {
    # The parameter must not be named $Case: the fixture path variable is $case,
    # and PowerShell would resolve it to this local parameter inside the block.
    param([string]$Label, [scriptblock]$Action, [string]$Pattern)
    $caught = $null
    try { & $Action | Out-Null } catch { $caught = $_.Exception.Message }
    if (-not $caught) { $failures.Add("${Label}: expected failure but none was raised"); return }
    if ($caught -notmatch $Pattern) { $failures.Add("${Label}: failure did not match '${Pattern}': $caught") }
}

try {
    # --- pass case ---------------------------------------------------------
    $case = New-Fixture 'pass'
    $msiPath = Join-Path $case 'Townlight.msi'
    $actualMsiSha = Set-Hash -Path $msiPath -Hash $msiSha
    $extract = Join-Path $case 'extract'
    [IO.Directory]::CreateDirectory($extract) | Out-Null
    $exePath = Join-Path $extract 'townlight-desktop.exe'
    $actualExeSha = Set-Hash -Path $exePath -Hash $exeSha
    Write-Receipt -Root $case -SourceCommit $sourceCommit -MsiSha $actualMsiSha -ExeSha $actualExeSha
    $msi = Assert-PublicationMsiIdentity -ArtifactRoot $case -ExpectedMsiSha256 $actualMsiSha
    if ($msi.Name -ne 'Townlight.msi') { $failures.Add('pass: identity did not return the MSI.') }
    $null = Assert-PublicationReceipt -ArtifactRoot $case -BuildRun $buildRun -SourceCommit $sourceCommit -ExpectedMsiSha256 $actualMsiSha -ExpectedExeSha256 $actualExeSha -ExpectedMsiFileName 'Townlight.msi'
    $exe = Assert-PublicationExtractedExecutable -SearchRoot $extract -ExpectedExeSha256 $actualExeSha
    if ($exe.Name -ne 'townlight-desktop.exe') { $failures.Add('pass: extraction did not return the EXE.') }

    # --- wrong MSI hash ----------------------------------------------------
    $case = New-Fixture 'wrong-msi-hash'
    $null = Set-Hash -Path (Join-Path $case 'Townlight.msi') -Hash $msiSha
    Assert-Caught 'wrong-msi-hash' { Assert-PublicationMsiIdentity -ArtifactRoot $case -ExpectedMsiSha256 ('d' * 64) } 'bytes differ'

    # --- more than one MSI -------------------------------------------------
    $case = New-Fixture 'two-msis'
    $null = Set-Hash -Path (Join-Path $case 'One.msi') -Hash $msiSha
    $otherSha = Set-Hash -Path (Join-Path $case 'Two.msi') -Hash $msiSha
    Assert-Caught 'two-msis' { Assert-PublicationMsiIdentity -ArtifactRoot $case -ExpectedMsiSha256 $otherSha } 'exactly one MSI'

    # --- receipt wrong source commit --------------------------------------
    $case = New-Fixture 'receipt-wrong-source'
    $msiShaHere = Set-Hash -Path (Join-Path $case 'Townlight.msi') -Hash $msiSha
    Write-Receipt -Root $case -SourceCommit ('e' * 40) -MsiSha $msiShaHere -ExeSha $exeSha
    Assert-Caught 'receipt-wrong-source' { Assert-PublicationReceipt -ArtifactRoot $case -BuildRun $buildRun -SourceCommit $sourceCommit -ExpectedMsiSha256 $msiShaHere -ExpectedExeSha256 $exeSha } 'source_commit'

    # --- wrong EXE hash ----------------------------------------------------
    $case = New-Fixture 'wrong-exe-hash'
    $extract = Join-Path $case 'extract'
    [IO.Directory]::CreateDirectory($extract) | Out-Null
    $null = Set-Hash -Path (Join-Path $extract 'townlight-desktop.exe') -Hash $exeSha
    Assert-Caught 'wrong-exe-hash' { Assert-PublicationExtractedExecutable -SearchRoot $extract -ExpectedExeSha256 ('f' * 64) } 'bytes differ'

    if ($failures.Count -gt 0) {
        throw ("Publication-build fixture failures:`n - " + ($failures -join "`n - "))
    }
    Write-Output 'Publication-build fixture: pass, wrong-msi-hash, two-msis, receipt-wrong-source, wrong-exe-hash passed; no valid signature or installed acceptance claimed.'
} finally {
    if (Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force }
}
