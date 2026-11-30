# Signed Windows 1.11.0.1 upgrade and uninstall

The hosted Windows run installed the published 1.10.0.1 MSI, seeded city records, and upgraded that installation to the published, signed 1.11.0.1 MSI. The installed application reopened the retained records. Elections approved and published an original notice and its correction at the same public URL. Article revisions 1 and 2 had separate Records attachment IDs and archive hashes. The signed application also completed backup, restore and readback before uninstall.

Windows Installer removed the application executable and product registration. All **3,601 tracked files** under the test city’s data and configuration directories matched before and after removal, by relative path, file size and SHA-256. Together they contained **134,799,799 bytes**. The manifest covers authoritative files and excludes caches, WebView directories, logs directories and the Station background log.

| Identity | Value |
| --- | --- |
| Signed 1.10.0.1 MSI SHA-256 | `8845a59ed5846f7ee3bd196f290610aa5d9c14dbd0794cf99f44f09d6ee55ea8` |
| Signed 1.11.0.1 MSI SHA-256 | `13db69a7bf64f2262d7f7371e94fde2a4409125c88b06d117ce0635075cb3fa2` |
| Installed 1.11.0.1 desktop SHA-256 | `68e355d81587de6f142fdc092cf570dab2f5c16b73092926256a20448191841c` |
| Signed build source | `b55c424a63ac95c0f5069cc61c64a29496e10dd6` |
| Hosted test harness | `2b9922988ec3f4a6a2b7204abba12d7c3808e959` |

The earlier hosted run completed Elections and stopped before uninstall when backup needed the Station database. The successful run used the signed application’s Station setup and readiness check before backup and stopped its writers before measuring preservation. [Earlier run](https://github.com/townlight/townlight/actions/runs/46360998969) · [Successful run and evidence artifact](https://github.com/townlight/townlight/actions/runs/46364881182) · [Two-PC acceptance](ACCEPTANCE-Windows-1.11.0.1-two-pc.md)
