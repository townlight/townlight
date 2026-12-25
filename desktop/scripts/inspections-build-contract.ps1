function Get-InspectionsBuildContract {
    param([string]$RepoRoot = (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent))
    $ContractPath = 'config/inspections-msi-candidate.json'
    $Contract = Get-Content -LiteralPath (Join-Path $RepoRoot $ContractPath) -Raw | ConvertFrom-Json
    $Pins = Get-Content -LiteralPath (Join-Path $RepoRoot 'config/inspections-preview-sources.json') -Raw | ConvertFrom-Json
    $Overlay = Get-Content -LiteralPath (Join-Path $RepoRoot 'desktop/src-tauri/tauri.inspections-candidate.conf.json') -Raw | ConvertFrom-Json
    if ($Contract.profile -ne 'inspections-preview' -or $Contract.sources_manifest -ne 'config/inspections-preview-sources.json' -or
        $Contract.tauri_config -ne 'src-tauri/tauri.inspections-candidate.conf.json' -or $Contract.development_only -ne $false -or
        $Contract.publication_allowed -ne $false -or $Contract.signing_eligible -ne $true -or
        $Contract.publication_requires_signed_acceptance -ne $true -or
        $Contract.source_branch -ne 'feat/utilities-library-elections-20261126' -or
        $null -ne $Contract.release_tag -or
        $Pins.profile -ne 'inspections-preview' -or $Pins.development_only -ne $false -or
        $Contract.desktop_version -ne '1.13.0-2' -or $Contract.windows_product_version -ne '1.13.0.2' -or
        $Overlay.version -ne $Contract.desktop_version -or $Overlay.identifier -ne 'org.townlight.windows.fixes.candidate' -or
        $Overlay.productName -ne 'Townlight' -or
        $Overlay.bundle.windows.wix.upgradeCode -ne '0b97efae-2a2e-4e88-a81c-3aad1a52c2cc' -or
        $Contract.inspections_package_version -ne '0.3.0+dev.2' -or $Contract.permitting_package_version -ne '0.3.0+dev.2' -or
        $Contract.core_package_version -ne '1.3.0.dev4' -or $Contract.records_package_version -ne '1.8.3' -or
        $Contract.service_requests_package_version -ne '0.2.0' -or
        $Contract.planning_package_version -ne '0.4.0.dev2' -or
        $Contract.meetings_package_version -ne '1.0.9' -or $Contract.code_package_version -ne '1.0.11' -or
        $Contract.zoning_package_version -ne '0.2.3' -or $Contract.access_package_version -ne '0.5.0' -or
        $Contract.notice_package_version -ne '0.3.0' -or $Contract.runtime_package_version -ne '0.5.0' -or
        $Contract.boards_package_version -ne '0.2.1' -or $Contract.contracts_package_version -ne '0.2.1' -or
        $Contract.procurement_package_version -ne '0.3.1' -or $Contract.data_package_version -ne '0.2.0' -or $Contract.budget_package_version -ne '0.2.0' -or $Contract.grants_package_version -ne '0.3.0' -or $Contract.station_package_version -ne '0.4.4' -or $Contract.communications_package_version -ne '0.2.1' -or $Contract.parks_package_version -ne '0.2.0' -or $Contract.fresh_profile_only -ne $false -or
        $Contract.utilities_package_version -ne '0.2.0' -or $Contract.library_package_version -ne '0.2.0' -or $Contract.elections_package_version -ne '0.2.0' -or $Contract.safety_package_version -ne '0.1.1' -or $Contract.legacy_upgrade_supported -ne $false) { throw 'Inspections release identity mismatch.' }
    $Repositories = @('townlight/core', 'townlight/sunshine', 'townlight/meetings', 'townlight/ordinances', 'townlight/zone', 'townlight/plan', 'townlight/notice', 'townlight/access', 'townlight/permit', 'townlight/inspect', 'townlight/station', 'townlight/boards', 'townlight/contracts', 'townlight/procure', 'townlight/data', 'townlight/budget', 'townlight/grants', 'townlight/311', 'townlight/comms', 'townlight/parks', 'townlight/utility', 'townlight/library', 'townlight/elections', 'townlight/safety')
    if (@(Compare-Object $Repositories @($Pins.sources.PSObject.Properties.Name)).Count) { throw 'Coordinated candidate requires exactly twenty-four component source pins.' }
    foreach ($Pin in $Pins.sources.PSObject.Properties) {
        if ($Pin.Value -notmatch '^[0-9a-f]{40}$') { throw "Invalid Inspections source pin: $($Pin.Name)" }
    }
    return @{Contract=$Contract; Pins=$Pins; ContractPath=$ContractPath; OverlayPath=$Contract.tauri_config; DevelopmentOnly=$false; RecordsVersion=$Contract.records_package_version}
}
