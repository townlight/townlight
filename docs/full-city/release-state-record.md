# Release state record

Dated planning record: the release state on November 30, 2026. For the current release and versions, see [current versions](../current-versions.md). It comes from section 5 of the build plan and section 1 of the acceptance plan. It writes state, not requirements.

## Release state on November 30, 2026

- The published beta was Windows 1.11.0.1, signed. It has its own acceptance record.
- Phase 0 (close 1.11.0.1) is closed. Run `46364881182` upgraded from signed 1.10.0.1, published an Elections notice and its correction, and kept the city files after uninstall. The receipt says passed for MSI `13db69a7…`.
- The two file lists of 3,601 files match before and after uninstall.
- The result is on main in `release/ACCEPTANCE-Windows-1.11.0.1-hosted-upgrade.md`, pull requests 365 and 366.
- Base commit for this record: `93db49190ea14080226745a4ea8703684ce30205` on `main`, checked November 30, 2026.

## Decisions (all closed November 30, 2026)

| # | Decision | State |
|---|---|---|
| A | Withdraw the "no systems of record" rule. | Closed: yes. The replacement charter must still go into the repo. |
| B | First supported state. | Closed: Colorado. |
| C | Storage for new department data. | Closed: PostgreSQL only; freeze other SQLite side stores. |
| D | Who writes the answer keys. | Closed: a separate key-writer session, checked against official documents. |
| E | Old vendor data. | Closed: clean cutover. |
| F | QuorumRelay. | Closed: make it the one import engine. |
| G | AI. | Closed: four levels; base works with no AI. |
| H | Staff sign-in. | Closed: local accounts stay; add OIDC as an option. |
| I | What the city host runs on. | Closed: a server program with no desktop, on Windows Server and Linux. |
| License | License for Townlight code. | Closed: Apache-2.0. |

## Where the build stands

- No department or spine code is written for the full-city build yet. Phase 1 is next.
- Phase 1 exits when fixtures and answer keys are committed with hashes, the replacement charter is in the repo, and the license work passes.
- Phase 2 (spine items S1 to S10) and Phase 3 (installed test harness) follow.

## Public evidence behind the starting point

- Signed Windows 1.11.0.1 release and installer: https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.11.0.1
- Current suite product catalog: https://github.com/townlight/townlight/blob/main/installer/modules.public-status.json
- Hosted signed upgrade and uninstall run: https://github.com/townlight/townlight/actions/runs/46360998969 (its terminal results belong to the 1.11.0.1 release record)

## Status rule

Update status from verified receipts only. Do not make status automation a prerequisite for the existing beta sprint.
