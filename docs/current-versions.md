# Component versions

Townlight for Windows 1.13.0.2 is a signed public beta, desktop build 1.13.0-2 on Townlight Core 1.3.0.dev4. It ships Townlight Core 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9 and Townlight Code 1.0.11.

| Product | Distribution | Windows 1.13.0.2 version |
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

Townlight for Windows 1.13.0.2 is a repair release. If the PostgreSQL database cannot be opened for Utilities, Library or Elections, that department now says that it is unavailable and does not open its older local file, so new records are not split between two places. A slow page load in Library or Elections no longer replaces the draft or item that you selected. It includes Townlight Core 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9 and Townlight Code 1.0.11. No module version changed from 1.13.0.1.

Townlight for Windows 1.13.0.2 was tested on the exact signed installer: a fresh installation and upgrades from 1.10.0.1, 1.11.0.1, 1.12.0.1 and 1.13.0.1 passed, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data.

[Signed Windows installer](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.2/Townlight-Windows-x64-1.13.0.2.msi) · [Release and checksums](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.2) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.2/ACCEPTANCE-Windows-1.13.0.2.md) · [Department workflow guide](windows-utilities-library-elections.md)

## Unpublished candidate

| Product | Distribution | Candidate version |
|---|---|---|
| Townlight Safety | civicsafety | 0.1.1 |

Townlight Safety 0.1.1 is on Townlight Core 1.3.0.dev4 in the `inspections-preview` candidate build only. It is not in Windows 1.13.0.2, has no standalone release, and installed acceptance is pending. See the [Safety D20 candidate guide](windows-safety.md).
