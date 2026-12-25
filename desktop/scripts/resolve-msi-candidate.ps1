param(
    [ValidateSet('automatic', 'zoning-beta', 'planning-preview', 'planning-staff-beta', 'permitting-preview', 'inspections-preview')]
    [string]$RequestedProfile = 'automatic',
    [string]$SourceBranch = '',
    [switch]$SignForPublication
)
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
. (Join-Path $PSScriptRoot 'planning-build-contract.ps1')
. (Join-Path $PSScriptRoot 'permitting-build-contract.ps1')
. (Join-Path $PSScriptRoot 'inspections-build-contract.ps1')
$Contract = Get-Content (Join-Path $RepoRoot 'config/planning-msi-candidate.json') -Raw | ConvertFrom-Json
$BetaContract = Get-Content (Join-Path $RepoRoot 'config/planning-staff-beta.json') -Raw | ConvertFrom-Json
$CombinedContract = Get-Content (Join-Path $RepoRoot 'config/inspections-msi-candidate.json') -Raw | ConvertFrom-Json
$Modules = Get-Content (Join-Path $RepoRoot 'installer/modules.json') -Raw | ConvertFrom-Json
$Selected = $RequestedProfile
if ($Selected -eq 'automatic') {
    $Selected = if ($SourceBranch -eq $CombinedContract.source_branch -or $SourceBranch -in @('inspections/connected-workflow', 'release/townlight-beta-1', 'windows/budget-adoption', 'windows/grants-workflow', 'main')) { 'inspections-preview' } elseif ($SourceBranch -in @('permitting/connected-workflow', 'release/permitting-1-6-0-signing')) { 'permitting-preview' } elseif ($SourceBranch -eq $BetaContract.source_branch) { 'planning-staff-beta' } elseif ($SourceBranch -eq $Contract.source_branch) { 'planning-preview' } else { 'zoning-beta' }
}
$RecordsRef = ($Modules.modules | Where-Object { $_.id -eq 'townlight_records' }).source_commit
if ($RecordsRef -notmatch '^[0-9a-f]{40}$') { throw 'Default Records source requires an exact module-manifest pin.' }
$PlanningRef = ''
$PermittingRef = ''
$InspectionsRef = ''
$StationRef = ''
$BoardsRef = ''
$ContractsRef = ''
$ProcurementRef = ''
$DataRef = ''
$BudgetRef = ''
$GrantsRef = ''
$ServiceRequestsRef = ''
$CommunicationsRef = ''
$ParksRef = ''
$UtilitiesRef = ''
$LibraryRef = ''
$ElectionsRef = ''
$SafetyRef = ''
$TauriArgs = ''
$RuntimeProfile = $Selected
$PlanningContract = ''
$DesktopVersion = ''
if ($Selected -in @('planning-preview', 'planning-staff-beta')) {
    $Build = Get-PlanningBuildContract -Profile $Selected -RepoRoot $RepoRoot
    $Contract = $Build.Contract
    $Pins = $Build.Pins
    if ($Build.DevelopmentOnly -and $SignForPublication) {
        throw 'Planning MSI candidate is unsigned and private; signing/publication is not permitted.'
    }
    if ($SignForPublication -and $SourceBranch -ne 'main') {
        throw 'Planning publication signing requires an explicit manual main-branch run.'
    }
    $RecordsRef = $Pins.sources.'townlight/sunshine'
    $PlanningRef = $Pins.sources.'townlight/plan'
    # An allowlisted literal, never user-supplied command text.
    $TauriArgs = if ($Selected -eq 'planning-preview') { '--config src-tauri/tauri.planning-candidate.conf.json' } else { '--config src-tauri/tauri.planning-staff-beta.conf.json' }
    $RuntimeProfile = 'planning-preview'
    $PlanningContract = $Build.ContractPath
    $DesktopVersion = $Contract.desktop_version
}
if ($Selected -eq 'permitting-preview') {
    if ($SignForPublication -and $SourceBranch -ne 'main') {
        throw 'Permitting publication signing requires an explicit manual main-branch run.'
    }
    $Build = Get-PermittingBuildContract -RepoRoot $RepoRoot
    $RecordsRef = $Build.Pins.sources.'townlight/sunshine'
    $PlanningRef = $Build.Pins.sources.'townlight/plan'
    $PermittingRef = $Build.Pins.sources.'townlight/permit'
    $RuntimeProfile = 'permitting-preview'
    $PlanningContract = $Build.ContractPath
    $DesktopVersion = $Build.Contract.desktop_version
    $TauriArgs = '--config src-tauri/tauri.permitting-candidate.conf.json'
}
if ($Selected -eq 'inspections-preview') {
    if ($SignForPublication -and $SourceBranch -ne 'main') {
        throw 'Inspections publication signing requires an explicit manual main-branch run.'
    }
    $Build = Get-InspectionsBuildContract -RepoRoot $RepoRoot
    $RecordsRef = $Build.Pins.sources.'townlight/sunshine'
    $PlanningRef = $Build.Pins.sources.'townlight/plan'
    $PermittingRef = $Build.Pins.sources.'townlight/permit'
    $InspectionsRef = $Build.Pins.sources.'townlight/inspect'
    $StationRef = $Build.Pins.sources.'townlight/station'
    $BoardsRef = $Build.Pins.sources.'townlight/boards'
    $ContractsRef = $Build.Pins.sources.'townlight/contracts'
    $ProcurementRef = $Build.Pins.sources.'townlight/procure'
    $DataRef = $Build.Pins.sources.'townlight/data'
    $BudgetRef = $Build.Pins.sources.'townlight/budget'
    $GrantsRef = $Build.Pins.sources.'townlight/grants'
    $ServiceRequestsRef = $Build.Pins.sources.'townlight/311'
    $CommunicationsRef = $Build.Pins.sources.'townlight/comms'
    $ParksRef = $Build.Pins.sources.'townlight/parks'
    $UtilitiesRef = $Build.Pins.sources.'townlight/utility'
    $LibraryRef = $Build.Pins.sources.'townlight/library'
    $ElectionsRef = $Build.Pins.sources.'townlight/elections'
    $SafetyRef = $Build.Pins.sources.'townlight/safety'
    $RuntimeProfile = 'inspections-preview'
    $PlanningContract = $Build.ContractPath
    $DesktopVersion = $Build.Contract.desktop_version
    $TauriArgs = '--config src-tauri/tauri.inspections-candidate.conf.json'
}
$Result = [ordered]@{product_profile=$Selected; runtime_profile=$RuntimeProfile; records_ref=$RecordsRef; planning_ref=$PlanningRef; permitting_ref=$PermittingRef; inspections_ref=$InspectionsRef; station_ref=$StationRef; boards_ref=$BoardsRef; contracts_ref=$ContractsRef; procurement_ref=$ProcurementRef; data_ref=$DataRef; budget_ref=$BudgetRef; grants_ref=$GrantsRef; service_requests_ref=$ServiceRequestsRef; communications_ref=$CommunicationsRef; parks_ref=$ParksRef; utilities_ref=$UtilitiesRef; library_ref=$LibraryRef; elections_ref=$ElectionsRef; safety_ref=$SafetyRef; tauri_args=$TauriArgs; planning_contract=$PlanningContract; desktop_version=$DesktopVersion}
if ($env:GITHUB_OUTPUT) {
    foreach ($Key in $Result.Keys) { "$Key=$($Result[$Key])" | Out-File -LiteralPath $env:GITHUB_OUTPUT -Append -Encoding utf8 }
}
$Result | ConvertTo-Json
