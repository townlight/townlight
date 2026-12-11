# Component versions

Townlight Windows 1.12.0.1 is a signed public beta, desktop build 1.12.0-1, with Townlight Utilities, Townlight Library, and Townlight Elections for staff-led public workflows.

| Product | Distribution | Windows 1.12.0.1 version |
|---|---|---|
| Townlight Core | townlight-core | 1.3.0.dev3 |
| Townlight Records | townlight-records | 1.8.0.dev7 |
| Townlight Meetings | townlight-meetings | 1.0.6 |
| Townlight Code | townlight-code | 1.0.9 |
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

Windows 1.12.0.1 keeps Utilities, Library, and Elections records, their handoffs to other products, and staff sign-in sessions in the city's PostgreSQL database. Website publications are queued for the portal in the same database. When a publication signing key is configured, they carry a signature, and a portal set up with the city's trusted keys refuses publications without a valid one. Before release, two hosted runs used a signed pre-release build: a [fresh installation](https://github.com/townlight/townlight/actions/runs/48582615181) and an [upgrade from signed 1.10.0.1](https://github.com/townlight/townlight/actions/runs/48582635795). Both passed the Utilities, Library, and Elections workflows, website publication, backup, and recovery, and both confirmed the database storage and, with signing keys configured for the test, signed publications. An upgrade from 1.11.0.1, two-PC acceptance, and long Station live recording were not checked for 1.12.0.1. Earlier results apply only to their own release; see the [1.11.0.1 two-PC report](../release/ACCEPTANCE-Windows-1.11.0.1-two-pc.md).

[Signed Windows installer](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.12.0.1/Townlight-Windows-x64-1.12.0.1.msi) · [Release and checksums](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.12.0.1) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.12.0.1/ACCEPTANCE-Windows-1.12.0.1.md) · [Department workflow guide](windows-utilities-library-elections.md)
