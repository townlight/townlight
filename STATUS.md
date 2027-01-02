# Townlight Windows beta status

## Windows 1.13.0.3 signed public beta

Townlight for Windows 1.13.0.3 is a signed public beta, desktop build 1.13.0-3 on Townlight Core 1.3.0.dev4.

Townlight for Windows 1.13.0.3 is a feature update. It adds the Request pile and draft answers to Townlight Records on Windows: a clerk can bring in public records requests from email files, lists, or a read-only mailbox, count due dates under the Colorado and Massachusetts records laws, and draft, approve, and send answers one request at a time. It adds released-before copies, a requester's private page for requests sent from the town website, and optional local-AI help to find repeat requests (off until an administrator turns it on). Townlight Safety 0.1.1 is included as an unpublished `inspections-preview` candidate: it stores approved public information, training records, and aggregate statistics, excludes criminal-justice information, and is not police records. The city website gets fixes for Parks, 311, email preferences, meeting captions, and public records requests. Security fixes stop the Resident/Public walk-up screen from showing other people's records requests and clear staff data when switching to Resident/Public. Townlight Core is 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9, and Townlight Code 1.0.11. No module version changed from 1.13.0.2.

Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data. Station needs a fast PC: it records 1080p at 30 frames per second on the processor only (no graphics-card encoder). Make a test recording of a few minutes before relying on it.

[Signed Windows installer](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/Townlight-Windows-x64-1.13.0.3.msi) · [Release and checksums](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) · [Department workflow guide](docs/windows-utilities-library-elections.md)

## What is in Windows 1.13.0.3

The [request pile guide](docs/windows-records-request-pile.md) covers the Records **Request pile** tab and draft answers, released-before copies, the requester's private page for town website requests, and the optional local-AI repeat finding (off until an administrator turns it on; needs a 7.2 GB download and runs only on the city computer). The city website adds public records requests and the matching portal pages (`0014` portal migration); city IT must run `migrate` and update the city computer to 1.13.0.3. Records lists and search load in bounded pages, and a held-back original or a stopped copy stays out of a release package.

Townlight Safety 0.1.1 (`civicsafety`) is included as an unpublished `inspections-preview` candidate (not in Windows 1.13.0.2; no standalone release; Safety backup and restore proof on the installed product is pending). See the [Safety D20 candidate guide](docs/windows-safety.md) and the [portal guide](docs/portal/guide.md).

Live Microsoft 365 or Google mailbox sign-in has not been tried against a real tenant. There is no in-app switch to turn off the town website connection; after restoring an older backup, check the requester private pages, take back what came back or make a new private link where needed, and ask city IT to run `python manage.py requeue_records_requests --since <day>` on the town website server. After **Restore Latest Backup**, the previous Data and config folders are kept beside the profile as `.townlight-restore-old-*` folders; Townlight does not remove them.

## Windows 1.11.0.1 · Previous Utilities, Library, and Elections release

Windows 1.11.0.1 was the signed public beta that introduced Townlight Utilities, Townlight Library, and Townlight Elections for staff-led public workflows. See its [release and installed acceptance](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.11.0.1).

## Windows 1.10.0.1 · Previous 311, Communications, and Parks release

See its [operator guide](docs/windows-311-communications-parks.md) and [release acceptance](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.10.0.1).

## Windows 1.9.2.1 · Shared staff and approved portal publication

The previous signed MSI added shared Windows host/workstation workflows for Meetings and Records, reviewed council packet revisions, and queued delivery of separately approved packets and recording copies to the separately deployed portal. [Release and downloads](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.2.1) · [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/ACCEPTANCE-Windows-1.9.2.1.md).

Acceptance used synthetic data and a test portal on the physical Windows host with a clean Windows Sandbox guest on the same PC. It does not establish recovery under another Windows account, on a production portal or in city network operation, direct MSI upgrade from an earlier version, new hardware or broadcast acceptance, or PDF/UA and full assistive-technology review.

## Windows 1.9.1.1 · Historical Station preview release

The prior release included Open Hall branding, Records setup checks, Station 0.4.4 and its tested ten-second camera and microphone preview. Its C920 test and other release evidence apply to Windows 1.9.1.1 only. [Historical release](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.1.1) · [Historical acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.1.1/ACCEPTANCE-Windows-1.9.1.1.md).

## Shared meeting imports · Windows 1.8.1.1

Shared meeting imports were introduced in 1.8.1.1 and remain available in 1.13.0.3; earlier test scope is version-specific.

Windows 1.8.1.1 added shared meeting imports for 31 source families, with 34 supported source/format pairs. Installed Windows Sandbox checks exercised preview, save and durable readback using public captures and fixtures, plus the documented Townlight handoffs. These checks do not establish automatic discovery on every live portal or a complete retest of every module.

[All 31 sources, formats and handoffs](https://townlight.org/manuals/meeting-imports.html) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.1.1/ACCEPTANCE-Windows-1.8.1.1.md).

Windows 1.8.1.1 had fresh-install acceptance. An in-place upgrade to 1.8.1.1 was not exercised. The previous Windows 1.8.0.1 release tested upgrade from 1.7.2.1; that result applies to 1.8.0.1. Before an existing-city evaluation, back up city data and settings, close Townlight, keep the existing %LOCALAPPDATA%\CivicSuite profile, and use the same Windows account. Keep the prior installer and a restore path. Station continues to use its separately configured service.

The accepted MSI contained Townlight Runtime 0.3.1 and Meetings 1.0.6 distributions. Its health version strings still reported Runtime 0.3.0 and Meetings 1.0.5. Default-branch source corrected those display strings; the signed MSI and its exact build source remain unchanged.

The Windows desktop uses Tauri and Microsoft Edge WebView2 with packaged local services.

<!-- BEGIN GENERATED MODULE STATUS (scripts/docs/render_public_status.py) -->

## Status Legend

Status labels below are the suite's shared status set, generated from
[`installer/modules.public-status.json`](installer/modules.public-status.json) — the same source the [module explorer](docs/module-explorer.html) renders.

- **Shared platform:** The shared platform every module depends on; always installed.
- **Candidate â€” installed acceptance pending:** Prepared software; completion and publication require the recorded exact-candidate acceptance.
- **Published beta capability:** Available in a published bounded Townlight desktop beta or recorded standalone release; select the documented profile and read its limits.

## Module Status (24 kept modules)

| Module | Version | Status | Released | Note |
|---|---|---|---|---|
| Townlight Core | 1.3.0.dev4 | Shared platform | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Records | 1.8.3 | Published beta capability | 2026-12-20 | Included in Townlight for Windows 1.13.0.3. See the release for installed acceptance. |
| Townlight Meetings | 1.0.9 | Published beta capability | 2026-12-20 | Included in Townlight for Windows 1.13.0.3. See the release for installed acceptance. |
| Townlight Code | 1.0.11 | Published beta capability | 2026-12-20 | Included in Townlight for Windows 1.13.0.3. See the release for installed acceptance. |
| Townlight Access | 0.5.0 | Published beta capability | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Zoning | 0.2.3 | Published beta capability | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Planning | 0.4.0.dev2 | Published beta capability | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Permitting | 0.3.0+dev.2 | Published beta capability | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Inspections | 0.3.0+dev.2 | Published beta capability | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Notice | 0.3.0 | Published beta capability | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Station | 0.4.4 | Published beta capability | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Boards & Commissions | 0.2.1 | Published beta capability | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Contracts | 0.2.1 | Published beta capability | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Procurement | 0.3.1 | Published beta capability | 2026-11-09 | Included in Windows 1.9.2.1. See the signed release for current installed checks and limits; this does not create a standalone release of the module. |
| Townlight Data | 0.2.0 | Published beta capability | 2026-11-23 | Included in Windows beta with acceptance scope; no standalone artifact. |
| Townlight Budget | 0.2.0 | Published beta capability | 2026-11-23 | Included in Windows beta with acceptance scope; no standalone artifact. |
| Townlight Grants | 0.3.0 | Published beta capability | 2026-11-23 | Included in Windows beta with acceptance scope; no standalone artifact. |
| Townlight 311 | 0.2.0 | Published beta capability | 2026-11-27 | Included in Townlight for Windows 1.10.0.1. See the release for installed acceptance. |
| Townlight Communications | 0.2.1 | Published beta capability | 2026-12-11 | Included in Townlight for Windows 1.12.0.1. See the release for installed acceptance. |
| Townlight Parks | 0.2.0 | Published beta capability | 2026-11-27 | Included in Townlight for Windows 1.10.0.1. See the release for installed acceptance. |
| Townlight Utilities | — | Published beta capability | 2026-11-28 | Version 0.2.0 in the Windows 1.11.0.1 beta. Hosted checks covered cited 311 replies and replay. |
| Townlight Library | — | Published beta capability | 2026-11-28 | Version 0.2.0 in the Windows 1.11.0.1 beta. Hosted workflows and post-exit portal, mail, and archive verified. |
| Townlight Elections | — | Published beta capability | 2026-11-28 | Version 0.2.0 in the Windows 1.11.0.1 beta. Hosted fresh publication and correction verified. |
| Townlight Safety | — | Candidate â€” installed acceptance pending | — | Unpublished candidate in the inspections-preview build included in Windows 1.13.0.3; Safety backup and restore proof on the installed product is pending. D20 approved public information, non-sensitive training records and reviewed aggregate statistics only; no police records, CJI, CAD/RMS, dispatch, case management, Maps or live AI. No standalone release. |

<!-- END GENERATED MODULE STATUS -->

## Agent-Ready Standard v1.0 (unreleased main)

Townlight follows the [ForkCommons Agent-Ready Standard v1.0](https://github.com/forkcommons/.github/blob/main/docs/AGENT-READY-STANDARD.md). The signed Windows 1.13.0.3 beta ships Townlight Core 1.3.0.dev4, which provides Level 1 (install manifest and documentation) only. On unreleased `main` (Townlight Core 1.3.0.dev6), each module service adds the shared Level 3 discovery, operator policy, scoped delegated token, audit and human-only gate surface. The next Windows release adds **Agent Access**: one MCP endpoint at `POST /api/v1/agent/mcp` on the Townlight computer, with tools for all 22 department parts. It is off until an administrator turns it on and makes a key in **Settings**. An agent can look and save drafts. People approve, release, publish, send, pay and delete. See the [Agent Access guide](docs/windows-agent-access.md). The umbrella repository publishes the suite-level [install-manifest.json](install-manifest.json), [docs/AGENT-API.md](docs/AGENT-API.md) and static [docs/llms.txt](docs/llms.txt).

## Resident portal

The portal that matches Windows 1.13.0.3 is the [`portal/` source at the 1.13.0.3 tag](https://github.com/townlight/townlight/tree/townlight-windows-v1.13.0.3/portal), which is also inside the release's `Townlight-Windows-1.13.0.3-Corresponding-Source.zip`. The signed Windows MSI does not install the portal; deploy it separately with the [portal guide](https://townlight.org/manuals/portal.html). The portal guide and [synthetic acceptance](docs/portal/acceptance.md) describe the Meetings, Station and Records publication workflow and its limits. The [November 2026 portal prerelease](https://github.com/townlight/townlight/releases/tag/townlight-beta-1-resident-portal) is an older portal kept for history.
