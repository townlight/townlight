# Component versions

Townlight for Windows 1.13.0.3 is a signed public beta, desktop build 1.13.0-3 on Townlight Core 1.3.0.dev4. It ships Townlight Core 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9 and Townlight Code 1.0.11.

| Product | Distribution | Windows 1.13.0.3 version |
|---|---|---|
| Townlight Core | townlight-core | 1.3.0.dev4 |
| Townlight Records | townlight-records | 1.8.3 |
| Townlight Meetings | townlight-meetings | 1.0.9 |
| Townlight Code | townlight-code | 1.0.11 |
| Townlight Zoning | townlight-zoning | 0.2.3 |
| Townlight Planning | townlight-planning | 0.4.0.dev2 |
| Townlight Permitting | townlight-permitting | 0.3.0+dev.2 |
| Townlight Inspections | townlight-inspections | 0.3.0+dev.2 |
| Townlight Station | townlight-station | 0.4.4 |
| Townlight Access | townlight-access | 0.5.0 |
| Townlight Notice | townlight-notice | 0.3.0 |
| Townlight Boards & Commissions | townlight-boards | 0.2.1 |
| Townlight Contracts | townlight-contracts | 0.2.1 |
| Townlight Procurement | townlight-procurement | 0.3.1 |
| Townlight Data | townlight-data | 0.2.0 |
| Townlight Budget | townlight-budget | 0.2.0 |
| Townlight Grants | townlight-grants | 0.3.0 |
| Townlight 311 | townlight-311 | 0.2.0 |
| Townlight Communications | townlight-comms | 0.2.1 |
| Townlight Parks | townlight-parks | 0.2.0 |
| Townlight Utilities | civicutility | 0.2.0 |
| Townlight Library | civiclibrary | 0.2.0 |
| Townlight Elections | civicelections | 0.2.0 |
| Townlight Runtime | townlight-runtime | 0.5.0 |

Townlight for Windows 1.13.0.3 is a feature update. It adds the Request pile and draft answers to Townlight Records on Windows: a clerk can bring in public records requests from email files, lists, or a read-only mailbox, count due dates under the Colorado and Massachusetts records laws, and draft, approve, and send answers one request at a time. It adds released-before copies, a requester's private page for requests sent from the town website, and optional local-AI help to find repeat requests (off until an administrator turns it on). Townlight Safety 0.1.1 is included as an unpublished `inspections-preview` candidate: it stores approved public information, training records, and aggregate statistics, excludes criminal-justice information, and is not police records. The city website gets fixes for Parks, 311, email preferences, meeting captions, and public records requests. Security fixes stop the Resident/Public walk-up screen from showing other people's records requests and clear staff data when switching to Resident/Public. Townlight Core is 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9, and Townlight Code 1.0.11. No module version changed from 1.13.0.2.

Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data.

[Signed Windows installer](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/Townlight-Windows-x64-1.13.0.3.msi) · [Release and checksums](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) · [Department workflow guide](windows-utilities-library-elections.md)

## Unpublished candidate

| Product | Distribution | Candidate version |
|---|---|---|
| Townlight Safety | civicsafety | 0.1.1 |

Townlight Safety 0.1.1 is on Townlight Core 1.3.0.dev4 in the `inspections-preview` candidate build included in Windows 1.13.0.3 (not in Windows 1.13.0.2). It has no standalone release, and Safety backup and restore proof on the installed product is pending. See the [Safety D20 candidate guide](windows-safety.md).

## Unreleased main

Unreleased `main` pins Townlight Core 1.3.0.dev6 and adds the shared Agent-Ready Standard v1.0 runtime helpers per module. The signed Windows 1.13.0.3 MSI remains on Townlight Core 1.3.0.dev4 and provides Level 1 install manifest and documentation only.
