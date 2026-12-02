# Scope and evidence matrix

One table traces every row D01 to D39 to its proof. It comes from sections 4 and 5 of the acceptance plan and section 6A of the build plan. Section 6A wins where they differ: payroll, dispatch and police records are built, not connected.

This order writes requirements. It does not copy what the code does today.

Status values: `required` means every supported city needs it. `profile-specific` means only a city profile that does that function installs it. A city that does not do a function does not install that part.

Owner is the role that answers for the row. Release is the target release. Phase is the build-plan phase. Test ID is the planned acceptance test. Highest evidence is the level from section 6 of the acceptance plan: (1) source/unit, (2) real database/interface, (3) installed signed service, (4) multi-machine and clean-host recovery, (5) delivered downloads and documents. Receipt, failure and retest result are empty now and say `none yet`.

| Row | Requirement | Required or optional | Profile | Owner | Release | Phase | Test ID | Highest evidence | Receipt | Failure and retest result |
|---|---|---|---|---|---|---|---|---|---|---|
| D01 | Shared identity, audit chain, department boundaries and scoped access to authorized records and interfaces. | required | core | Engineering | full-city | 2 | T-D01 | 4 | none yet | none yet |
| D02 Records | Intake, search, exemptions, redaction, release, retention, litigation holds and disposal; a hold blocks disposal. | required | core | Records officer | full-city | 4 | T-D02-R | 4 | none yet | none yet |
| D02 Legal | Attorney workspace: matters, privilege tags that follow a document into Records, privilege log and hold notices. | required | core | City attorney | full-city | 8 | T-D02-L | 4 | none yet | none yet |
| D03 | Structured motions and votes, quorum and tally, adopted derived from the vote, one notice system, ordinance citation chain to Code and Records. | required | core | Clerk | full-city | 4 | T-D03 | 3 | none yet | none yet |
| D04 | Boards and commissions: appointments, vacancies, terms, eligibility, reminders, public roster and access by seat dates. | required | core | Clerk | full-city | 4 | T-D04 | 3 | none yet | none yet |
| D05 | Planning and zoning: staged parcel import, split/merge/renumber history, effective-dated districts, applications, review, hearing and decision. | required | core | Planner | full-city | 7 | T-D05 | 4 | none yet | none yet |
| D06 | Permits and inspections: revisions, review routing, fee calculation, issuance guard, inspections, offline sync, certificate and enforcement. | required | core | Inspector | full-city | 7 | T-D06 | 4 | none yet | none yet |
| D07 | Public works: asset registry, maintenance schedule, work order from 311, materials, labor, photos, completion and cost allocation. | required | core | Public works crew | full-city | 7 | T-D07 | 4 | none yet | none yet |
| D08 | 311, communications and parks: resident intake, protected tracking, announcements and email, park catalog and payment reconciliation. | required | core | Parks coordinator | full-city | 4 | T-D08 | 4 | none yet | none yet |
| D09 | Library: program authoring, approval, scheduled publication, correction, archive, and a named library system integration. | required | core | Librarian | full-city | 4 | T-D09 | 3 | none yet | none yet |
| D10 | Elections: official-source entry, independent approval, versioned notices and same-URL correction. No ballot, registration or tabulation. | required | core | Election official | full-city | 0 | T-D10 | 3 | none yet | none yet |
| D11 | Open data and public read API: dataset registry, snapshot approval, approved fields only, versioned read API, cache invalidation and retraction. | required | core | Records officer | full-city | 4 | T-D11 | 3 | none yet | none yet |
| D12 | Regulatory watch: approved sources, immutable retrieval evidence, deterministic classification, human triage and cited draft handoffs. | required | core | Records officer | full-city | 4 | T-D12 | 3 | none yet | none yet |
| D13 | Finance and budget: chart of accounts, appropriation, commitments, AP/AR, cash, bank reconciliation, close, reopen and immutable balanced journals. | required | core | Finance officer | full-city | 5 | T-D13 | 4 | none yet | none yet |
| D14 | Procurement and contracts: sealed bids, timed opening, conflict disclosure, award, PO, three-way match, contract limits and public award notices. | required | core | Finance officer | full-city | 6 | T-D14 | 4 | none yet | none yet |
| D15 | Grants: award, eligibility period, match, project budget, reimbursable expenditure, drawdown, reporting deadline and closeout. | required | core | Finance officer | full-city | 6 | T-D15 | 4 | none yet | none yet |
| D16 | Utility accounts and billing: meters, effective rates and tiers, readings, bill runs, adjustments, delinquency, approved shutoff and reconnection. | required | core | Utility operator | full-city | 6 | T-D16 | 4 | none yet | none yet |
| D17 | Licensing and local tax: applications, renewals under versioned rules, return, amendment, receipt, refund and delinquency review. | required | core | Finance officer | full-city | 6 | T-D17 | 4 | none yet | none yet |
| D18 | HR and payroll built in Townlight: positions, timesheets, leave, gross to net, deductions, yearly tax tables, tax filings, direct deposit and GL posting. | required | core | Payroll administrator | full-city | 8 | T-D18 | 4 | none yet | none yet |
| D19 | Court as a separate install: citation, docket, hearing, disposition, sealing, authorized warrant decision, payment plan and remittance. | profile-specific | court | Court | full-city | 8 | T-D19 | 4 | none yet | none yet |
| D20 | Public safety on the general host: approved public information, non-sensitive training and reviewed aggregate statistics only. | required | core | Police records clerk | full-city | 8 | T-D20 | 4 | none yet | none yet |
| D21 | Fire and EMS: nonclinical preplans, hydrant/inspection references and an approved incident-reporting interface to the named system. | profile-specific | public-safety | Dispatcher | full-city | 8 | T-D21 | 4 | none yet | none yet |
| D22 | Clerk election filings: candidate affidavits, nomination petitions, campaign finance, initiative/referendum/recall petitions and certificate of votes. | required | core | Election official | full-city | 4 | T-D22 | 3 | none yet | none yet |
| D23 | Probation: adult and juvenile cases referred by the court, conditions, check-ins and fees. | profile-specific | court | Probation officer | full-city | 8 | T-D23 | 4 | none yet | none yet |
| D24 | Pension plans: members, contributions, benefits and payments for the city's own plans. | profile-specific | optional | Pension administrator | full-city | 8 | T-D24 | 4 | none yet | none yet |
| D25 | Risk and claims: liability claims, workers' compensation claims, reserves and payments. | required | core | Risk manager | full-city | 6 | T-D25 | 4 | none yet | none yet |
| D26 | Fleet and facilities: vehicles, buildings, maintenance, fuel and cost charge-back to departments. | required | core | Fleet manager | full-city | 7 | T-D26 | 3 | none yet | none yet |
| D27 | Electric utility operations: outage reports, crew dispatch, switching records, service orders and meter data. Scope not yet defined. | profile-specific | optional | Utility operator | full-city | 7 | T-D27 | 4 | none yet | none yet |
| D28 | Internet service: subscriber accounts, plans, orders, installs and billing, billed apart from the utility bill. | profile-specific | optional | Utility operator | full-city | 6 | T-D28 | 4 | none yet | none yet |
| D29 | Airport: hangar and tie-down leases, tenants and fees. Scope not yet defined. | profile-specific | optional | Finance officer | full-city | 6 | T-D29 | 3 | none yet | none yet |
| D30 | Body camera and evidence: evidence intake, chain of custody, retention and release requests with large files. | profile-specific | public-safety | Police records clerk | full-city | 8 | T-D30 | 4 | none yet | none yet |
| D31 | Victim services and co-responder cases: restricted case notes, referrals and follow-up. | profile-specific | public-safety | Police records clerk | full-city | 8 | T-D31 | 4 | none yet | none yet |
| D32 | Animal licensing and control: licenses, renewals, calls, bites and impound records. | required | core | Inspector | full-city | 6 | T-D32 | 3 | none yet | none yet |
| D33 | Emergency management: plans, resources, activations and damage reports. | required | core | Dispatcher | full-city | 7 | T-D33 | 3 | none yet | none yet |
| D34 | Golf: tee times, passes and point of sale for three courses, reusing Parks. | profile-specific | optional | Parks coordinator | full-city | 6 | T-D34 | 3 | none yet | none yet |
| D35 | Housing vouchers: applicants, wait list, eligibility, vouchers, landlord payments and federal reports. | profile-specific | optional | Housing specialist | full-city | 8 | T-D35 | 4 | none yet | none yet |
| D36 | Public engagement site: projects, surveys, comments and moderation. | required | core | Clerk | full-city | 4 | T-D36 | 3 | none yet | none yet |
| D37 | Maps and GIS: map layers, address and parcel lookup for every module, and public map pages. | required | core | Planner | full-city | 7 | T-D37 | 3 | none yet | none yet |
| D38 | Dispatch: 911 call records, unit status, call assignment, timers and maps. Separate install. | profile-specific | public-safety | Dispatcher | full-city | 8 | T-D38 | 4 | none yet | none yet |
| D39 | Police records: reports, persons, property, cases, state crime reporting and sealing. Separate install. | profile-specific | public-safety | Police records clerk | full-city | 8 | T-D39 | 4 | none yet | none yet |

## Notes

- D02 has two rows: the records office (D02 Records) and the attorney workspace (D02 Legal). Both carry the D02 number from the plans.
- Payroll (D18), dispatch (D38) and police records (D39) are built rows. Section 6A of the build plan wins over the acceptance plan where they differ.
- A row passes only on the installed product. A module-repo test is level 1 evidence only.
- Receipt, failure and retest result stay `none yet` until a verified receipt exists.
