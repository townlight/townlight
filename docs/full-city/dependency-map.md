# Dependency map

This records what each row needs first. It comes from the phase order in section 5 of the build plan and the "Needs first" column in section 6A.2. It writes requirements only.

## Row dependencies

| Row | Needs first | Phase |
|---|---|---|
| D01 Core and Access | Phase 1 fixtures and role list; spine item S1 | 2 |
| D02 Records | Phase 2 spine (S1, S5) | 4 |
| D02 Legal | D02 Records; spine S1 | 8 |
| D03 Meetings chain | Phase 2 spine (S1, S6) | 4 |
| D04 Boards | Phase 2 spine | 4 |
| D05 Planning and Zoning | Phase 2 spine | 7 |
| D06 Permits and inspections | Phase 2 spine; fee posting waits for D13 | 7 |
| D07 Public Works | Phase 2 spine | 7 |
| D08 311, Comms, Parks | Phase 2 spine; park settlement match waits for D13 | 4 |
| D09 Library | Phase 2 spine; a named library system | 4 |
| D10 Elections | Phase 0 (closed) | 0 |
| D11 Open data and public API | Phase 2 spine (S8) | 4 |
| D12 Regulatory Watch | Phase 2 spine | 4 |
| D13 Finance and Budget | Phase 2 spine (S4 money type) | 5 |
| D14 Procurement and Contracts | D13 | 6 |
| D15 Grants | D13 | 6 |
| D16 Utilities | D13; spine S2 and S6 | 6 |
| D17 Licensing and local tax | D13 | 6 |
| D18 HR and payroll | spine S1; D13 for GL posting | 8 |
| D19 Court | D13 for remittance; a separate install, database and keys | 8 |
| D20 Public safety | spine S1; D37 for maps | 8 |
| D21 Fire and EMS | a named receiving system | 8 |
| D22 Clerk election filings | spine S1 and S2 | 4 |
| D23 Probation | D19 | 8 |
| D24 Pension plans | D13 and D18 | 8 |
| D25 Risk and claims | D13 | 6 |
| D26 Fleet and facilities | D07 and D13 | 7 |
| D27 Electric utility operations | D07 and D16; scope not yet defined | 7 |
| D28 Internet service | D16 | 6 |
| D29 Airport | D13; scope not yet defined | 6 |
| D30 Body camera and evidence | D38 | 8 |
| D31 Victim services | spine S1 | 8 |
| D32 Animal licensing and control | D17 | 6 |
| D33 Emergency management | spine S1 | 7 |
| D34 Golf | D08 and D13 | 6 |
| D35 Housing vouchers | D13 | 8 |
| D36 Public engagement site | D08 | 4 |
| D37 Maps and GIS | D05 | 7 |
| D38 Dispatch | spine S1; D37 | 8 |
| D39 Police records | spine S1; D38 | 8 |

## Spine items (Phase 2)

These ten items come before any department. Rows above that name a spine item depend on it.

| Item | Build | Blocks |
|---|---|---|
| S1 | One role list read by Rust and Python; department grant ledger; sensitivity classes; session revocation; optional OIDC. | Every row that checks a role. |
| S2 | One shared source, approval and receipt package; self-approval a setting; move Library, Elections and Utilities to it on PostgreSQL with a migration. | D09, D10, D16, D22. |
| S3 | One store inventory; encrypted backup; off-host copy; restore to a clean PC. | Every row's recovery evidence. |
| S4 | One money type (integer cents plus currency, one rounding rule); remove the Budget float path. | D13 and every money row. |
| S5 | Every module writes the hash-chained audit log; signed checkpoint and verify command. | Every row's audit evidence. |
| S6 | One durable handoff with source ID, exact revision, approval, correlation ID and receipt. | D02, D03, D08, D16. |
| S7 | One workstation allow-list that every department registers in. | Every department screen. |
| S8 | Portal signed manifest bound to city, stream, revision and sequence; key rotation and revocation. | D11 and the portal rows. |
| S9 | A slice template and generator. | Every new department. |
| S10 | Many users; the city host is a service with no desktop on Windows Server and Linux; stored sign-ins; every record uses one edit rule; more than one worker process. | Every row at scale. |

## Phase order

- Phase 2 and Phase 3 run together.
- Phases 4, 5 and 7 can run together after Phase 2.
- Nothing in Phase 6 starts before Phase 5 passes.
- Phase 1 exits before any department or spine code is built.
