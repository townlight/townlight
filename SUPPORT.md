# Townlight Windows beta support

## Windows 1.13.0.3 signed public beta

Townlight for Windows 1.13.0.3 is a signed public beta, desktop build 1.13.0-3 on Townlight Core 1.3.0.dev4.

Townlight for Windows 1.13.0.3 is a feature update. It adds the Request pile and draft answers to Townlight Records on Windows: a clerk can bring in public records requests from email files, lists, or a read-only mailbox, count due dates under the Colorado and Massachusetts records laws, and draft, approve, and send answers one request at a time. It adds released-before copies, a requester's private page for requests sent from the town website, and optional local-AI help to find repeat requests (off until an administrator turns it on). Townlight Safety 0.1.1 is included as an unpublished `inspections-preview` candidate: it stores approved public information, training records, and aggregate statistics, excludes criminal-justice information, and is not police records. The city website gets fixes for Parks, 311, email preferences, meeting captions, and public records requests. Security fixes stop the Resident/Public walk-up screen from showing other people's records requests and clear staff data when switching to Resident/Public. Townlight Core is 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9, and Townlight Code 1.0.11. No module version changed from 1.13.0.2.

Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data.

[Signed Windows installer](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/Townlight-Windows-x64-1.13.0.3.msi) · [Release and corresponding source](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) · [Department workflow guide](docs/windows-utilities-library-elections.md)

## Historical Windows 1.9.3.1 release

Windows 1.9.3.1 is an earlier signed Suite release. It included Data reviewed Contract datasets, Budget adoption, Grants award/report and archive workflows.

[Release and downloads](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.3.1) · [Signed Windows MSI](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/Townlight-Windows-x64-1.9.3.1.msi) · [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/ACCEPTANCE-Windows-1.9.3.1.md) · [Maintainer handoff](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/HANDOFF-Windows-1.9.3.1.md)

## Windows 1.9.2.1 shared staff release

The previous signed MSI supported shared Meetings and Records use from Windows workstations, reviewed council packet revisions, and queued delivery of separately approved material to a separately deployed portal. Review the [release and downloads](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.2.1), [signed MSI](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/Townlight-Windows-x64-1.9.2.1.msi), and [acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/ACCEPTANCE-Windows-1.9.2.1.md).

Acceptance used synthetic data and a test portal on the physical Windows host with a clean Windows Sandbox guest on the same PC. It does not establish recovery under another Windows account, on a production portal or in city network operation, direct MSI upgrade from an earlier version, new hardware or broadcast acceptance, or PDF/UA and full assistive-technology review.

For install and recovery issues, back up city data and settings before changing an existing profile. The 1.9.2.1 acceptance does not cover direct MSI upgrades from earlier versions. The Townlight Portal server is not installed by the MSI.

## Installation and recovery

**Fresh installation.** Run the signed Windows 1.13.0.3 MSI, then follow first-run setup with an empty database and a new Townlight profile. Follow the [first-run instructions](https://townlight.github.io/manuals/suite.html#first-run).

**Upgrading an existing installation.** Back up city data and settings before changing an existing profile. Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data. Follow the [backup, recovery and maintenance guidance](https://townlight.github.io/manuals/suite.html#backup-recovery-and-maintenance). Preserve existing data and backups. Do not rename or delete the compatibility profile directory `%LOCALAPPDATA%\CivicSuite` to work around a setup problem.

Verify the downloaded MSI against the [Windows 1.13.0.3 release checksums](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/SHA256SUMS-Windows-1.13.0.3.txt) and check its Authenticode signature is `Valid`, with signer Scott Converse. Use the exact [release link](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3); GitHub's Latest download resolves to this public beta. See the [acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) for the installed checks and limits.

For setup problems, consult [troubleshooting](https://townlight.github.io/manuals/suite.html#troubleshooting) before filing an installer issue. Do not remove a database or existing profile as a troubleshooting shortcut. See the [Windows staff workflow guide](https://townlight.github.io/manuals/windows-staff-workflows.html) for roles and cross-module staff workflows.

### Earlier release context

Windows 1.9.1.1 added Open Hall branding, clerk workflow improvements, Records setup checks and Station 0.4.4. Its C920 camera and microphone result applies only to that release; it does not establish the 1.9.2.1 hardware limits stated above. The [1.9.1.1 release](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.1.1) and [acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.1.1/ACCEPTANCE-Windows-1.9.1.1.md) retain their original identities.

Windows 1.8.1.1 added shared meeting imports for 31 source families, with 34 supported source/format pairs. Its installed checks used public captures and fixtures; they do not establish automatic discovery on every live portal or a complete retest of every module. See [all 31 sources and formats](https://townlight.github.io/manuals/meeting-imports.html) and the [1.8.1.1 acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.1.1/ACCEPTANCE-Windows-1.8.1.1.md).

## Where to report a problem

| Area | Issue tracker |
| --- | --- |
| Installer, first run, desktop shell, documentation or cross-product workflow | [Townlight Suite](https://github.com/townlight/townlight/issues) |
| Shared identity, permissions, audit or platform services | [Core](https://github.com/townlight/core/issues) |
| Public records | [Records](https://github.com/townlight/sunshine/issues) |
| Meetings, agendas, votes or minutes | [Meetings](https://github.com/townlight/meetings/issues) |
| Municipal code, proposals or adoption | [Code](https://github.com/townlight/ordinances/issues) |
| Accessibility reviews, drafts or exports | [Access](https://github.com/townlight/access/issues) |
| Notice review, approval, proof or archive | [Notice](https://github.com/townlight/notice/issues) |
| Zoning | [Zoning](https://github.com/townlight/zone/issues) |
| Planning | [Planning](https://github.com/townlight/plan/issues) |
| Permitting | [Permitting](https://github.com/townlight/permit/issues) |
| Inspections | [Inspections](https://github.com/townlight/inspect/issues) |
| Station capture or media handoff | [Station](https://github.com/townlight/station/issues) |

If you cannot identify the owning product, start with the Suite issue tracker.
For questions and evaluation feedback, use
[Townlight Discussions](https://github.com/townlight/townlight/discussions).

## What to include

- Installed version (**1.13.0.3**) and Windows version.
- The selected products/profile and whether this was a fresh installation.
- Steps to reproduce, what you expected and what happened.
- Redacted error messages, logs or screenshots, using synthetic data where possible.

Do not attach resident information, credentials, tokens, database copies or
unredacted backups to public issues. Do not post security vulnerabilities in
public issues: follow the [security policy](https://github.com/townlight/townlight/blob/main/SECURITY.md)
and report privately to the affected repository.

## Separate deployments and evidence

The [resident portal](https://townlight.github.io/manuals/portal.html) requires
separate deployment. The Windows installer does not provision a public website.
Standalone CivicCast remains a separate product. The current Windows acceptance
uses synthetic data and does not establish a live city deployment or physical
broadcast acceptance. Follow each product guide for its supported workflow.
