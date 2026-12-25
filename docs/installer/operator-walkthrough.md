# Townlight Windows Operator Walkthrough

## Current public Windows beta 1.9.1.1

1. Download the [signed Windows x64 MSI](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.1.1/Townlight-Windows-x64-1.9.1.1.msi) and verify its published SHA-256 and timestamped Authenticode signature. Use a Windows x64 machine with Microsoft WebView2.
2. For an upgrade from 1.9.0.1, back up city data and settings, close Townlight, and run the MSI under the same Windows account with the existing profile. Keep `%LOCALAPPDATA%\CivicSuite`. The [release acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.1.1/ACCEPTANCE-Windows-1.9.1.1.md) identifies the build used for each check. Direct upgrades from 1.8.2.1 and older were untested for 1.9.1.1.
3. On a new machine, create the city profile and named administrator, choose backup storage, and complete health verification. Finish the Records setup if prompted. Local AI setup can be deferred.
4. For recording, enable the bundled Station service in setup, then choose and preview your camera and microphone. See the [Station manual](https://townlight.github.io/manuals/station.html) and [Windows staff guide](https://townlight.github.io/manuals/windows-staff-workflows.html).

## Windows 1.9.2.1 candidate shared staff setup

Use a dedicated Windows account on a city-managed host. Initialize the full Townlight profile under that account and create named Townlight staff accounts with their normal roles. Keep the city data and backups in protected local folders. Station setup and recording input configuration stay on the host.

Set `TOWNLIGHT_SHARED_STAFF_HOST=1` in the host process environment and run the installed `townlight-desktop.exe --townlight-staff-host start` under the dedicated account. Use the same account and environment for `health` and `stop`. Configure Windows startup to run the host independently of staff sign-in. Keep the Townlight and Station runtime ports private. Configure the city’s HTTPS reverse proxy to forward only `/staff/v1/*` to `127.0.0.1:15480`. The proxy certificate must match the private DNS name and be trusted by the client PCs. Do not expose PostgreSQL or proxy other routes.

On each Windows staff PC, install the same candidate and set `TOWNLIGHT_SHARED_ORIGIN` to the city’s private HTTPS origin before starting Townlight. Sign in with a named Townlight account. Meetings and Records share the city host’s data. Station controls and other modules remain on the host for this workflow. A disconnected client must reconnect to the host before staff can commit changes.

In Meetings, save a packet snapshot, choose the staff or public edition, then preview and approve that edition. When saving a public version, explicitly select eligible agenda items and attachments. Only those selected public materials appear in its PDF and agenda index. Keep the prior approved revision when preparing a correction. If the city operates its own resident site, follow the [portal guide](../portal/guide.md) for separate packet and recording publication approval.

### Back up or replace a shared host

Use Townlight’s normal backup to produce a verified cold backup. Export a separate recovery envelope with `desktop/scripts/Protect-TownlightRecovery.ps1` and the city’s document-encryption certificate. Keep the encrypted envelope apart from the backup. Keep the recovery certificate’s private key with the city’s recovery operators. The ordinary backup does not contain the database password or document encryption key.

On a replacement host, install the candidate and initialize the same Windows profile and data paths. Preserve any automatic setup backups separately and leave only the verified city backup in the configured backup folder. System Health selects the newest eligible backup when you restore. Keep the host service stopped after restore. Before starting PostgreSQL, import the matching envelope with `Protect-TownlightRecovery.ps1 -Action Import`. The script verifies the restored database against the backup before installing those keys. Recreate the city’s Windows startup task and proxy settings. Verify named staff, meeting snapshots, approved packet downloads, Records attachments and Station media before restoring staff access. Reapply site or device credentials from the city’s protected credential store when needed.

## Historical Records + Meetings + Code + Zoning 1.4.0-beta.1 public beta

Published October 21, 2026. Four connected Townlight products run locally through
bundled Python services and PostgreSQL, with Core, Notice and Access supporting
them. This is a bounded Windows public beta, not general availability or completion
of the full municipal suite.

[Download the signed Windows installer](https://github.com/townlight/townlight/releases/tag/townlight-records-meetings-code-zoning-v1.4.0-beta.1) ·
[Signed acceptance and limits](townlight-zoning-beta1-signed-acceptance.md) · [User manual](../../USER-MANUAL.md)

Records-only remains the installation default. Explicitly select **zoning-beta**
for Records, Meetings, Code and Zoning. Existing saved selections are preserved;
**city-core** continues to select Records, Meetings and Code without Zoning.
Planning, Permitting and Inspections are not enabled by zoning-beta.

Zoning imports staff-supplied EPSG:4326 GeoJSON bundles using PostgreSQL
17.10/PostGIS 3.6.2. Cited rules, human corrections, permitted Meetings history and
explicitly public immutable Zoning snapshots connect to Records with source
history and hashes preserved. Private notes remain protected. Answers are
informational, not zoning determinations, permit approvals or legal advice.

The exact signed MSI and embedded EXE passed independent signature/hash checks,
fresh installed workflows, populated signed 1.3 upgrade, backup/restore and
retained-data uninstall. Optional local AI is not required for these deterministic
workflows. Human response approval and final export remain separate from attaching
a source; no automatic public publication is introduced.

## Install, upgrade and recover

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

## Historical city-core walkthrough — original predecessor guidance

# City-Core Windows Local Operator Walkthrough

**Historical city-core walkthrough.** For Townlight Records 1.1.0-beta.3,
use the current [Townlight Records manual](../../USER-MANUAL.md).
Fresh Records setup includes Core, Records, Notice, and Access, not Meetings
or Code. Successfully replacing response text requires fresh approval;
failed generation and unrelated edits do not revoke approval. Use the exact
signed installer identified by completed release evidence after publication
approval. The older module versions and city-core selection below are retained
as historical predecessor guidance, not current candidate instructions.

This walkthrough is for a city clerk, city employee, or local IT helper installing the Windows Local city-core package on one Windows workstation.

The clerk path does not require Docker, WSL, a terminal, or a developer account. Legacy archive runners and Docker-based lifecycle scripts remain CI/developer proof tools, not the end-user installation path.

## What This Installs

The Windows Local city-core package installs:

- Townlight Core `1.2.0`
- Townlight Records `1.7.3`
- Townlight Meetings `1.0.4`
- Townlight Code `1.0.8`
- Townlight Notice `0.2.0`
- Townlight Access `0.4.0`
- Townlight desktop shell using Tauri/WebView2
- Portable local runtime payload for storage, services, file exports, backup/restore, and the local AI model runtime

Townlight Core is always installed. Townlight Records, Townlight Meetings, Townlight Code, Townlight Notice, and Townlight Access are selected as the City Core profile. Future modules remain visible only through the module manager contract until their package and proof gates pass.

## Before You Start

Have these ready:

- A 64-bit Windows 10 or Windows 11 workstation with the WebView2 runtime (already present on current Windows; the installer can provision it if missing).
- RAM: 32 GB recommended (16 GB is a workable minimum). The local Gemma 4 model needs about 6.7 GB resident at runtime on top of Windows, PostgreSQL, and the city services; 32 GB leaves comfortable headroom for the local database and the generation context.
- Free disk: at least 15 GB. That covers the ~1.65 GB MSI, the ~6.97 GB model file, and data/backup headroom. First-run setup enforces a 15 GB free-disk floor before it will download the model.
- Permission to install normal Windows desktop software.
- A stable internet connection for first install/model download unless the model file has already been staged by IT (see "Offline / Air-Gapped Model Pre-Staging").
- A city name, records contact, clerk contact, first local administrator name/email, and a backup folder location.

Do not install Docker Desktop or WSL for this product path. If the app asks for Docker, WSL, a terminal, or manual environment edits, this is a bug — please report it on the Townlight GitHub issue tracker (<https://github.com/townlight/townlight/issues>).

## Install

1. Open the Townlight Windows installer file.

2. Follow the installer screens. The installer places the app and portable runtime on the local machine and adds normal Windows uninstall support.

3. Open Townlight after install.

4. Complete first-run setup:
   - Confirm local install/data/backup folders.
   - Keep the City Core module profile selected.
   - Create the city profile.
   - Create the first local administrator.
   - Sign in as the first local administrator.
   - Choose the backup folder.
   - Download or resume the pinned Gemma 4 12B QAT Q4_0 model.
   - Verify the model checksum before enabling AI workflows.
   - Add clerk, records, code, or city-staff local users from Settings when staff
     need separate sign-in.
   - Run local health verification.

Use **Choose Folder** for the city data and backup locations. Staff may still
type a folder path when IT has supplied one, but normal setup should not require
manual Windows path copying.

The app should explain failures in plain English and keep repair, backup, restore, logs, support bundle, and uninstall reachable from System Health.

## Offline / Air-Gapped Model Pre-Staging

If the workstation cannot reach the internet during first run, IT can stage the
pinned Gemma model file ahead of time so first-run setup verifies it locally
instead of downloading it. The app never downloads the model silently; staging
just supplies the same file the download step would have fetched.

Pinned model file (from `desktop/runtime/gemma4-model.json`):

- File name: `gemma-4-12b-it-qat-q4_0.gguf`
- Size: 6,975,879,296 bytes (about 6.97 GB)
- SHA-256: `93567e57a8fe10b23569b9d9ec38cd005deedf71e29477c421a4b83f418a538b`
- Source: <https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf> at revision `29d097773436b69ff9feafd636ab4cf873786537` (content-addressed; the `resolve/main` pointer is mutable and drifted on 2026-07-17)

Procedure:

1. On a connected machine, download `gemma-4-12b-it-qat-q4_0.gguf` from the source
   above and confirm its SHA-256 matches the value listed here.
2. Run the installer and complete first-run setup up to the model step, confirming
   the city data folder so the data root exists.
3. At the model step, choose **Open Model Folder**. The app opens the `models`
   folder under the configured city data root (by default
   `%LOCALAPPDATA%\CivicSuite\Data\models`). Use this folder rather than typing a
   path; the app reads the model only from this exact location.
4. Copy the staged `gemma-4-12b-it-qat-q4_0.gguf` into that `models` folder. Keep
   the file name exactly as listed; a renamed file will not be found.
5. Back in first-run setup, choose **Verify Checksum**. The app checks the local
   file against the pinned size and SHA-256, records the verification, and
   registers the model. No download runs.
6. Continue with **Load Runtime Model** and local health verification as normal.

If verification fails, the file is the wrong build or was corrupted in transit;
re-stage from the source and confirm the SHA-256 before copying again.

## Verify The Install

After first-run setup, open System Health. Verify:

- Desktop shell is running locally.
- Local data store is installed and healthy.
- Task queue schema explains whether the PostgreSQL-backed Townlight Core queue is
  ready, needs migrations, or cannot be checked because workflow services are
  not running.
- Local AI model file is present, checksum-verified, loaded, and registered.
- Backup folder is configured.
- Local Users shows the first administrator and lets a signed-in local
  administrator add, disable, re-enable, and reset passcodes for staff accounts.
- Repair, backup, restore, logs, support bundle, and uninstall controls are visible behind local-admin access.

Use the module manager in Settings to confirm:

- City Core profile is selected.
- Townlight Core, Townlight Records, Townlight Meetings, Townlight Code, Townlight Notice, and Townlight Access are installed.
- Each installed module shows install, update, disable, remove, backup coverage, and export access state.
- Future modules are not presented as installed.

Use Local Users in Settings to confirm:

- The first local administrator cannot be disabled from the staff-user list.
- A staff passcode can be reset without hand-editing local files.
- A disabled staff account can be re-enabled by the local administrator.
- Clerk staff can work in Meetings & Notices.
- Clerk staff can work in Public Notices.
- Records staff can work in Records Requests.
- Code staff can work in Code & Ordinances.
- City staff can work across the city-core module set without receiving setup,
  runtime, backup, module-manager, or user-management authority.

## Clerk Smoke Test

Use the app screens, not a terminal:

When a workflow needs a local source document, packet attachment, release copy,
or code source file, use **Choose File** from the desktop app. Staff may still
type a path when IT has supplied one, but clerks should not have to browse
Windows folders manually for normal file evidence work.

- Meetings & Notices: create a meeting body with statutory basis/cadence/notice/quorum details, save meeting body roster members with roles/terms/contact details, submit an agenda intake item with department/source evidence, review it as ready for agenda, promote it into a meeting agenda, create a meeting for that body, add a manual agenda item when needed, record a structured staff report with recommendation/background/analysis/fiscal impact/alternatives/prior actions/preparer details, attach public packet files and closed-session addenda with citations and SHA-256 evidence, finalize the packet with prepared-by and review-note evidence before export, record closed-session basis/topics/timing/reconvene evidence with staff-only notes separated, calculate the notice deadline from meeting date/lead days/day type with the city/state holiday review warning, complete or confirm the notice checklist with meeting type/statutory basis/deadline/time zone/clerk approval, record notice posting date/location/method/confirmation, mark notice ready, export a records-ready packet/notice bundle with checksums, source references, public/staff classification, and export counts, generate or type minutes, add minute citation evidence for the current draft, record attendance from the saved member roster, save a quorum check from the attendance evidence, record a motion, record individual roll-call votes from the saved member roster, record vote/outcome summaries, record action items with owner/due/status/source details, adopt minutes, sign the adopted minutes with attestation evidence, record adopted ordinances/resolutions for Townlight Code sync, and archive the public record without exposing closed-session files, staff-only minute citations, staff-only closed-session notes, intake queue records, or local paths.
- Public Notices: open the Public Notices screen, enter the meeting date and legal basis, calculate the posting deadline, complete the notice checklist with clerk approval, record posting proof with date/location/method/confirmation, export the notice archive packet, and confirm the exported bundle appears in module exports and Search City Knowledge with the public-notice module label. Townlight Notice helps staff preserve checklist, posting, and archive evidence; it does not replace the city attorney or clerk's statutory judgment.
- Records Requests: create or submit a request, calculate the response deadline from received date/rule/day-count/day-type with staff review, manually override the response deadline and basis when needed, review the Request Timeline, public-safe Status Updates, Request Messages, Search Sessions, Request Documents, Exemption Decisions, Release Packages, and Notification Outbox, log generated notifications as sent after staff sends them, record search/citation notes, save durable search sessions with query/location/result evidence, attach local source documents with hash/citation evidence, attach release-ready or redacted copies with their own hash/reviewer/note evidence before package build, save release/redact/exempt decisions with source and basis evidence, build a checksummed release package manifest, add fee line items with the fee schedule or policy basis, record a fee waiver reason, generate or type a response draft, approve, export, mark fulfilled, and close.
- Resident/Public Records Requests: confirm that no request appears before a lookup, submit a public request, keep the returned request number, check status with the same submitted contact, confirm that only that request appears, choose Clear this screen, and confirm that the request and the typed text are gone. Also confirm Status Updates show safe progress without staff notes, search details, exemption reasoning, local paths, or internal audit details.
- Code & Ordinances: import a code source with title/citation/searchable text, preserve the source file as local evidence when available, verify the saved source shows filename/hash evidence without publishing local workstation paths, record sync state, generate or type guidance, approve guidance, publish source, answer a code question with citations, and create a clerk handoff.
- Accessibility: open the Accessibility tab, run a WCAG sample review, save it, confirm the saved review appears in the review list with its export button, and confirm it appears in Search City Knowledge.
- Search City Knowledge: search across local meeting, records, and code data with citations and module labels.

Risky civic actions should open a review panel before saving. Backup, restore, support bundle, repair, service stop, and uninstall should also open a review panel before running.

## Backup And Restore

Use System Health before major changes:

- **Backup Now** writes local data/config copies and a backup manifest.
- **Restore Latest Backup** creates a pre-restore safety backup before replacing local data/config from the latest backup.
- Restore should stop safely if no backup manifest exists.

Backups are local files. Keep backup folders somewhere the city can retain and protect according to its records and IT policy.

## Support Bundle

Use **Create Support Bundle** in System Health when city IT or Townlight
support asks for local runtime evidence. The app creates a timestamped folder
under the configured backup location with a README, support-manifest.json,
health-summary.json, runtime-state.json, and selected service logs. It does not
copy city records, uploaded documents, backup contents, or local secrets.

## Uninstall

Use **Prepare Uninstall** in System Health before removing Townlight:

- The app creates a final uninstall backup.
- The app stops local services.
- The app removes local data and setup/config state.
- After preparation succeeds, choose **Open Windows Uninstall** or use Windows
  Settings > Installed apps, find Townlight, and choose Uninstall.
- The Windows uninstall entry removes program files.

Reinstall should be able to restore from the final backup when the backup folder is available.

## Troubleshooting

If model download is interrupted, use **Download / Resume** in first-run setup.

If checksum verification fails, do not continue AI setup; download the pinned model again or ask IT for the correct file.

If a local service is unhealthy, use System Health **Check**, then **Repair** after reviewing the repair panel.

If disk space is low, free space and run health verification again.

If the app cannot write backups, choose a folder the local user can write and run backup again.

If the app asks for Docker, WSL, terminal commands, or manual config-file edits, this is a bug — please report it on the Townlight GitHub issue tracker (<https://github.com/townlight/townlight/issues>).
