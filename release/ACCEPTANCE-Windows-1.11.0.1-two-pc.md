# Townlight Windows 1.11.0.1 two-PC acceptance

On November 29, 2026, two physical Windows PCs completed the Utilities, Library, and Elections workflows as city host and staff workstation. The test used synthetic data, trusted HTTPS, the protected launcher, and the signed installer from the [1.11.0.1 public beta release](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.11.0.1).

| Artifact | Verified identity |
| --- | --- |
| Installer SHA-256 | `13db69a7bf64f2262d7f7371e94fde2a4409125c88b06d117ce0635075cb3fa2` |
| Installed desktop SHA-256 | `68e355d81587de6f142fdc092cf570dab2f5c16b73092926256a20448191841c` |
| Signed build source | `b55c424a63ac95c0f5069cc61c64a29496e10dd6` |

## Installed results

- **Utilities:** Both resident cases passed, including matching email, replay without duplication, and denial of unauthorized access.
- **Library:** The approved scheduled article reached the test portal, email recipient, and Records after the desktop closed. The signed desktop reopened and verified the result.
- **Elections:** The original and corrected versions both published, produced delivery receipts and separate Records archives, and retained their source revisions and approvals.
- **Restart and recovery:** The workstation read the same records after the desktop and authoritative services restarted. The staff test interface refused administrative maintenance. The signed local administrator on the same city host backed up and restored the fixture. The authenticated workstation independently verified two Utilities cases, three publication source revisions, two Communications articles, and the SHA-256 and byte length of each of the three downloaded Records archives.
- **Windows Security and cleanup:** Each PC recorded zero failed logons (event 4625) and zero account lockouts (event 4740) during the test window. The temporary test services and HTTPS proxy were removed.

A subsequent hosted run verified Elections after upgrading from 1.10.0.1 and preservation of city data through final uninstall. See the [hosted upgrade and uninstall results](ACCEPTANCE-Windows-1.11.0.1-hosted-upgrade.md). The [original release acceptance report](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.11.0.1/ACCEPTANCE-Windows-1.11.0.1.md) records coverage at publication.
