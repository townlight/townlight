## Windows 1.13.0.3 signed public beta

Townlight for Windows 1.13.0.3 is a signed public beta, desktop build 1.13.0-3 on Townlight Core 1.3.0.dev4.

Townlight for Windows 1.13.0.3 is a feature update. It adds the Request pile and draft answers to Townlight Records on Windows: a clerk can bring in public records requests from email files, lists, or a read-only mailbox, count due dates under the Colorado and Massachusetts records laws, and draft, approve, and send answers one request at a time. It adds released-before copies, a requester's private page for requests sent from the town website, and optional local-AI help to find repeat requests (off until an administrator turns it on). Townlight Safety 0.1.1 is included as an unpublished `inspections-preview` candidate: it stores approved public information, training records, and aggregate statistics, excludes criminal-justice information, and is not police records. The city website gets fixes for Parks, 311, email preferences, meeting captions, and public records requests. Security fixes stop the Resident/Public walk-up screen from showing other people's records requests and clear staff data when switching to Resident/Public. Townlight Core is 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9, and Townlight Code 1.0.11. No module version changed from 1.13.0.2.

Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data.

[Signed Windows installer](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/Townlight-Windows-x64-1.13.0.3.msi) · [Release and corresponding source](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) · [Department workflow guide](docs/windows-utilities-library-elections.md)

## Historical Windows 1.9.3.1 release

Windows 1.9.3.1 is an earlier signed Suite release. It included Data reviewed Contract datasets, Budget adoption, Grants award/report and archive workflows.

[Release and downloads](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.3.1) · [Signed Windows MSI](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/Townlight-Windows-x64-1.9.3.1.msi) · [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/ACCEPTANCE-Windows-1.9.3.1.md) · [Maintainer handoff](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/HANDOFF-Windows-1.9.3.1.md)

# Historical Windows 1.9.2.1 public beta

Windows 1.9.2.1 added shared Meetings and Records use from a Windows workstation through the city host, reviewed council packet revisions, and queued delivery of explicitly approved packets and recording copies to the separately deployed Townlight Portal.

[Download the signed Windows x64 MSI](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/Townlight-Windows-x64-1.9.2.1.msi) · [Release, corresponding source and checksums](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.2.1) · [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/ACCEPTANCE-Windows-1.9.2.1.md) · [Maintainer handoff](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/HANDOFF-Windows-1.9.2.1.md)

## Installed acceptance

The exact signed MSI was installed and exercised using synthetic data and a test portal on the physical Windows host and a clean Windows Sandbox guest on the same PC. The checks covered shared staff packet preparation, correction and approval; verified Station-to-Records transfer; approved portal delivery, retry and separate withdrawals; and same-machine cold recovery from a verified backup.

Acceptance used synthetic data and a test portal on the physical Windows host with a clean Windows Sandbox guest on the same PC. It does not establish recovery under another Windows account, on a production portal or in city network operation, direct MSI upgrade from an earlier version, new hardware or broadcast acceptance, or PDF/UA and full assistive-technology review.

The council packet PDF was printable and searchable. PDF/UA tagging and a full assistive-technology review were not verified.

## Historical Windows 1.9.2.1 install and upgrade

For a fresh installation, download the MSI and checksums from the release, verify its SHA-256 and timestamped Authenticode signature, and follow the first-run guide. Back up city data and settings before changing an existing installation. The published acceptance does not cover a direct MSI upgrade from an earlier version, so use the published recovery guidance and a verified backup.

## Historical Windows 1.9.2.1 portal deployment

The Windows MSI installs the desktop host and workstation application. It does not install the separately deployed Townlight Portal server or establish operation on a production portal or city network. Configure and test the portal separately before staff use.

Windows 1.9.1.1 and its C920 camera/microphone acceptance remain documented under that historical release and do not establish new hardware or broadcast acceptance for 1.9.2.1.
