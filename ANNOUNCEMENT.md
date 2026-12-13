## Windows 1.12.0.1 signed public beta

The signed beta updates Townlight Utilities, Townlight Library, and Townlight Elections for staff-led public workflows.

Windows 1.12.0.1 keeps Utilities, Library, and Elections records, their handoffs to other products, and staff sign-in sessions in the city's PostgreSQL database. Website publications are queued for the portal in the same database. When a publication signing key is configured, they carry a signature, and a portal set up with the city's trusted keys refuses publications without a valid one. Before release, two hosted runs used a signed pre-release build: a [fresh installation](https://github.com/townlight/townlight/actions/runs/48582615181) and an [upgrade from signed 1.10.0.1](https://github.com/townlight/townlight/actions/runs/48582635795). Both passed the Utilities, Library, and Elections workflows, website publication, backup, and recovery, and both confirmed the database storage and, with signing keys configured for the test, signed publications. An upgrade from 1.11.0.1, two-PC acceptance, and long Station live recording were not checked for 1.12.0.1. Earlier results apply only to their own release; see the [1.11.0.1 two-PC report](release/ACCEPTANCE-Windows-1.11.0.1-two-pc.md).

[Signed Windows installer](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.12.0.1/Townlight-Windows-x64-1.12.0.1.msi) · [Release and corresponding source](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.12.0.1) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.12.0.1/ACCEPTANCE-Windows-1.12.0.1.md) · [Department workflow guide](docs/windows-utilities-library-elections.md)

## Historical Windows 1.9.3.1 release

Windows 1.9.3.1 is an earlier signed Suite release. It includes Data reviewed Contract datasets, Budget adoption, Grants award/report and archive workflows.

[Release and downloads](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.3.1) · [Signed Windows MSI](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/Townlight-Windows-x64-1.9.3.1.msi) · [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/ACCEPTANCE-Windows-1.9.3.1.md) · [Maintainer handoff](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/HANDOFF-Windows-1.9.3.1.md)

# Townlight Windows public beta 1.9.2.1 is available

Windows 1.9.2.1 adds shared Meetings and Records use from a Windows workstation through the city host, reviewed council packet revisions, and queued delivery of explicitly approved packets and recording copies to the separately deployed Townlight Portal.

[Download the signed Windows x64 MSI](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/Townlight-Windows-x64-1.9.2.1.msi) · [Release, corresponding source and checksums](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.2.1) · [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/ACCEPTANCE-Windows-1.9.2.1.md) · [Maintainer handoff](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/HANDOFF-Windows-1.9.2.1.md)

## Installed acceptance

The exact signed MSI was installed and exercised using synthetic data and a test portal on the physical Windows host and a clean Windows Sandbox guest on the same PC. The checks covered shared staff packet preparation, correction and approval; verified Station-to-Records transfer; approved portal delivery, retry and separate withdrawals; and same-machine cold recovery from a verified backup.

Acceptance used synthetic data and a test portal on the physical Windows host with a clean Windows Sandbox guest on the same PC. It does not establish two physical PCs, recovery on another computer or account, production portal or city network operation, direct MSI upgrade from an earlier version, new hardware or broadcast acceptance, or PDF/UA and full assistive-technology review.

The council packet PDF was printable and searchable. PDF/UA tagging and a full assistive-technology review were not verified.

## Install and upgrade

For a fresh installation, download the MSI and checksums from the release, verify its SHA-256 and timestamped Authenticode signature, and follow the first-run guide. Back up city data and settings before changing an existing installation. The published acceptance does not cover a direct MSI upgrade from an earlier version, so use the published recovery guidance and a verified backup.

## Portal deployment

The Windows MSI installs the desktop host and workstation application. It does not install the separately deployed Townlight Portal server or establish operation on a production portal or city network. Configure and test the portal separately before staff use.

Windows 1.9.1.1 and its C920 camera/microphone acceptance remain documented under that historical release and do not establish new hardware or broadcast acceptance for 1.9.2.1.
