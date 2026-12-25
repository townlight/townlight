# Townlight Troubleshooting

## Current Windows beta 1.8.0.1

1. Download the [signed Townlight Windows x64 MSI](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.0.1/Townlight-Windows-x64-1.8.0.1.msi) from the [Windows beta 1.8.0.1 release](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.8.0.1). Verify the published SHA-256 and timestamped Authenticode signature. Use a Windows x64 machine with Microsoft WebView2.
2. For an upgrade from 1.7.2.1, back up the city profile and data, close Townlight, install the new MSI and reopen under the same Windows account. Keep `%LOCALAPPDATA%\CivicSuite`. On first launch, let Townlight finish refreshing the bundled Python runtime.
3. For a new setup, choose the local storage and the profile labeled **Townlight Inspections candidate** (it installs all 23 modules). Create the city profile and named administrator, choose backup storage and complete health verification. Finish the Records migration step when offered. Local AI setup can be deferred.
4. Open the staff workspace using the role listed in the [Windows staff guide](https://townlight.github.io/manuals/windows-staff-workflows.html). Configure Station using its [separate local service guide](https://townlight.github.io/manuals/station.html).

See the [installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.0.1/ACCEPTANCE-Windows-1.8.0.1.md) for the tested Windows configuration.

If setup reports that services are still starting, leave Townlight open and let the health check finish. If it reports an error, keep the profile and backup intact. Use the displayed System Health details and include the failing check in a support report. Redact resident records and credentials.

For a pending upgrade refresh, let the existing local operation finish before retrying. If the retry repeats the same failure, retain the data and collect the service details for [support](https://townlight.github.io/support.html).

## Historical 1.4 installation and recovery

1. Download `Townlight_1.4.0-1_x64_en-US.msi` and its signing receipt/evidence from
   the linked 1.4 release. Desktop version is **1.4.0-1**; Windows ProductVersion
   is **1.4.0.1**. Verify the published checksum and timestamped publisher signature.
2. For an upgrade, back up existing work, close Townlight and run the MSI. The
   populated signed 1.3 upgrade was verified; that result does not certify every
   possible older-version upgrade. Preserve the existing profile and data.
3. Choose the profile explicitly. Records-only remains default; enable
   **zoning-beta** for all four connected products. Complete administrator setup
   and explicit Python/PostgreSQL activation. Optional model setup can be deferred
   with **Continue without local AI**.
4. After applying zoning-beta during a 1.3 upgrade, open System Health. Stop City
   workflow services and Task queue, then PostgreSQL. Run City workflow services
   → Repair to refresh the PostgreSQL/PostGIS and Python runtime. Wait for services
   to finish warming up. This upgrade requires these manual service steps.
5. If Repair reports locked `icudt67.dll`, stop those services before retrying.
   Do not delete the database or profile. Use canonical backup/restore for current
   work; historical JSON is migration evidence, not a fallback writer.

For Zoning, use **Import parcel dataset** with the documented complete GeoJSON
envelope, configure rules against authoritative public Code sources, inspect
provenance and retain human corrections. Only explicitly public immutable source
snapshots may attach to Records. Review the response and approve it before export.

Use System Health for backup, restore and support bundles. Ordinary uninstall
preserves data; export and back up before removing the app. Keep real resident
data, credentials and unredacted backups out of public issues.

[Historical signed release](https://github.com/townlight/townlight/releases/tag/townlight-records-meetings-code-zoning-v1.4.0-beta.1) · [Manual](../USER-MANUAL.md).

## Historical Records + Meetings + Code 1.3.0-beta.1

Choose city-core explicitly in setup or Settings for the three connected
products plus Core, Notice and Access. Upgrades preserve the prior module
selection. After selecting city-core, apply it and use **System Health → City
workflow services → Repair** to refresh the per-user Python payload/migrations.
Let outstanding operations finish; do not delete data or bypass maintenance.
The [current acceptance record](installer/townlight-records-meetings-code-beta1-acceptance.md)
identifies the exact signed MSI/EXE and environment limits. Optional native
Meetings AI minutes/transcription and the wider suite are not claimed complete.

The following 1.2 and earlier notes describe preserved predecessor releases.

## Townlight Records + Meetings 1.2.0-beta.1

For connected work, choose **Townlight Records + Meetings** in setup or Settings.
After a Records beta.3 upgrade, apply that selection and use **System Health →
City workflow services → Repair** to refresh the payload and start its database
dependency. If an operation is still active, let it finish before retrying.
Do not delete municipal data or revert to legacy JSON to work around a service
failure. Code and optional native Meetings AI/transcription are not part of this
release claim. See the [connected acceptance record](installer/townlight-records-meetings-beta1-acceptance.md).

Use the current [Records manual](../USER-MANUAL.md) for installation and setup.
Earlier beta.2 drafts are not accepted releases. The original beta.2 startup
defect is corrected by statically linking the desktop CRT; do not install
unrelated runtime packages to disguise an unaccepted candidate.

If export reports approval is required after response text changes, review the
new text and approve it explicitly. Failed AI generation does not replace the
old response or revoke its approval. Assignment, deadline, and other unrelated
edits do not revoke approval. Historical notes and exports are retained.

Local AI is optional; **Continue without local AI** supports deterministic
Records setup. Ordinary Windows uninstall preserves municipal data. Use the
application's backup-first **Prepare Uninstall** only when intentionally
removing the local profile, and retain the final backup.

After a beta.3 upgrade, use **Repair** for **Townlight Records services**, then
**Finish Records Migration**, as described in the manual. An unavailable Records
service is not an empty database: start/repair it rather than editing the old
JSON. Backup/restore leaves services stopped until restarted. If maintenance
says to finish current operations, allow the current refresh/action to finish
before retrying; do not remove the safety guard or force a concurrent operation.

The acceptance environment used a normally registered Microsoft WebView2 runtime.
It did not establish compatibility with enforced Smart App Control or enterprise
allowlisting. If Windows blocks a bundled runtime, preserve the error and consult
your administrator; do not disable workstation protections to imitate a test guest.

## Historical city-core troubleshooting

The older names, versions, and module selections below describe the predecessor.

**Last verified:** 2026-07-02

This guide covers the umbrella city-core documentation truth path and the Windows Local MSI desktop app. Module-specific bugs still belong in the relevant module repo.

The Windows Local clerk path is a Tauri/WebView2 desktop app installed from an MSI. It does not use Docker, WSL, a terminal, or developer tooling. The Docker/WSL lifecycle scripts are a legacy Linux/developer CI proof path only, never the MSI operator's path. For the full install flow, see [installer/operator-walkthrough.md](installer/operator-walkthrough.md).

## City-Core App Will Not Start

1. Confirm the workstation is 64-bit Windows 10/11 with WebView2 installed and has the recommended 32 GB RAM (16 GB is a workable minimum; the local model needs about 6.7 GB resident at runtime on top of Windows, Postgres, and services).
2. Download the MSI from the official Townlight release page and verify its SHA-256 checksum matches the published hash.
3. After install, open Townlight from the Start menu or desktop shortcut.
4. If the app opens but a local service is unhealthy, open System Health, run **Check**, then **Repair** after reviewing the repair panel.

If the app asks for Docker, WSL, a terminal, or manual config-file edits, this is a bug — please report it on the Townlight GitHub issue tracker (<https://github.com/townlight/townlight/issues>).

## Model Download, Resume, Or Checksum Fails

The Gemma 4 12B QAT model (about 6.97 GB) is downloaded at first run from Hugging Face and served by the bundled Ollama runtime. The installer enforces a 15 GB free-disk floor for the model download.

1. If the download is interrupted, use **Download / Resume** in first-run setup.
2. If checksum verification fails, do not continue AI setup. Download the pinned model again or ask IT for the correct file.
3. If disk is low, free space (at least 15 GB) and run the model setup and health verification again.
4. Until the model file is present, checksum-verified, loaded in Ollama, and registered in the local model registry, AI workflows stay disabled. Confirm all of those in System Health.

## A Local Service Is Unhealthy

1. Open System Health and run **Check** to see which service (desktop shell, local data store, task queue, AI model runtime) is failing and why, in plain English.
2. Review the repair panel, then use **Repair**.
3. If the task queue schema needs migrations, System Health explains that; complete the migration step it offers.
4. Use **Backup Now** before any major repair, and **Restore Latest Backup** if a repair leaves data in a bad state.

## Artifact Hash Or Attestation Does Not Match

Use the live trust path:

1. Verify the generated `SHA256SUMS` or release manifest that belongs to the package you are running.
2. Confirm the package came from the official Townlight source or the recorded active run evidence path.
3. Confirm `installer/modules.json` `source_commit` values match the vendored source commits for all six city-core modules (Townlight Core, Townlight Records, Townlight Meetings, Townlight Code, Townlight Notice, and Townlight Access).
4. For Townlight Code module release assets, compare the published SHA256 and attestation bundle recorded in module release evidence.

Do not reuse old installer artifacts; always download the current release from the official GitHub Releases page and verify its SHA-256.

## Verifying The MSI Is Authentic

The Windows MSI is Authenticode code-signed via Azure Trusted Signing. To verify a download came from an authorized source:

1. Compare the MSI's SHA-256 checksum with the hash published on the official Townlight releases page.
2. Right-click the MSI file, select **Properties**, open the **Digital Signatures** tab, and confirm it lists a **verified publisher** (not "Unknown Publisher").

## Windows SmartScreen When You Run The Installer

Because the signing certificate is new, Windows SmartScreen may still show **"Windows protected your PC"** the first time you run the installer. This does **not** mean the file is unsafe:

1. Click **More info**.
2. Confirm the **Publisher** shows a **verified publisher** — not "Unknown Publisher".
3. Click **Run anyway**.

This prompt is normal for a newly code-signed application and stops appearing on its own as the certificate builds download reputation over time.

## The App Cannot Write Backups

Backups are local files written under the configured backup folder.

1. Confirm the backup folder is set in System Health.
2. If writes fail, choose a folder the signed-in local user can write to and run **Backup Now** again.
3. Keep backup folders somewhere the city can retain and protect according to its records and IT policy.

<a id="townlight_access-city-core-status"></a>

## Townlight Access City-Core Status

Townlight Access v0.4.0 is the sixth city-core module. The current v1.0.2 MSI installs all six city-core modules, including Townlight Access with its on-screen Accessibility tab. If a doc or status surface says otherwise, check the current truth surfaces below.

## Where To Check Current Truth

- Plain-English status: [../STATUS.md](../STATUS.md)
- Operator FAQ: [../FAQ.md](../FAQ.md)
- User manual: [../USER-MANUAL.md](../USER-MANUAL.md)
- Recovery status: [release-recovery-status.md](release-recovery-status.md)
- Downstream pins and source commits: [release-lockstep/downstream-pins.md](release-lockstep/downstream-pins.md)
