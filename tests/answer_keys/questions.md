# Questions — results the files do not settle

Each item says what is missing and what it blocks. The key states the rule and the behaviour;
it does not invent the missing value. "Files" means the five files in this folder.

## Ledger variants (§ 5)

**Q1 — Fund-split share.** The reference example has one fund; the "fund splits" variant gives
no split percentage or fund allocation for it. Blocked: the per-fund amounts in
`LEDGER-REF-V1`. The generic rule (each line to its owning fund, each fund balanced, totals
126 000 debits and credits) is keyed.

**Q2 — Which entry is reversed.** "A closed-period reversal" does not say which message is
reversed. Blocked: the exact reversing journal in `LEDGER-REF-V2`. The rule (immutable closed
period, reversal in an open period, no edit) is keyed, with J1 worked as an example.

**Q3 — Bank fee amount.** No fee amount is given. Blocked: the cash balance in
`LEDGER-REF-V3`. The entry form is keyed.

**Q4 — NSF return fee.** No bank return fee is given. Blocked: whether the NSF variant's cash
is 99 000 or 99 000 minus a fee. The $100.00 return itself is keyed.

## Case E2E-C1-01

**Q5 — Undefined meeting ID.** The chain names `MTG-C1-2027-01-12`; test-cities.md defines no
such ID. The 2027-01-12 meeting is `EVT-C1-0001`. Blocked: a literal match of the chain.
The key maps the ID and records the defect.

**Q6 — Agenda posting time.** The 24-hour notice rule (S6) needs a posting time; the files give
only the meeting time. Blocked: a pass/fail on meeting notice for both cities. The key does
not assert compliance.

**Q7 — Ordinance notice deadline (City 1).** City 1 is home rule; no charter or municipal code
is in the folder, and no state statute in the named sources sets a deadline for publishing an
ordinance notice. Status: **no source found**. Blocked: the deadline only; the notice content
is fixed by the fixture.

**Q8 — Executive-session record.** No vote tally for entering the session and no recording
retention date are given. Blocked: proof of the two-thirds vote and the 90-day retention for
`TC1-MTG-2027-04-13` and `TC2-MTG-2027-11-03`. The legal requirements are keyed from S6/S7.

## Case E2E-C1-02

**Q9 — Plan revision and attachment.** The case needs an "approved plan revision" and a
"recoverable attachment"; the files define neither for `APP-C1-2028-0031`. Blocked: those two
evidence items. The fee, parcel lineage and certificate are keyed.

**Q10 — Failed inspection.** No failed-inspection record exists, so the correction and
re-inspection half of the case cannot be exercised. Blocked: that half.

## Case E2E-C1-03

**Q11 — Eligible cost.** The files do not separate eligible from ineligible cost on
`WO-C1-2028-0442`. The key treats the whole 465 000 cents as eligible because no ineligible
line is defined. Confirm, or add the ineligible line.

## Case E2E-C1-04

**Q12 — No publication inside the outage.** `EVT-C1-0028` gives a 45-minute worker outage but no
publication is scheduled inside it. Blocked: the restart/recovery half of the case. The key
states the outage has no effect on the two defined publications.

**Q13 — Newspaper publication.** S10 requires the municipal election notice to be published in
a newspaper; the fixture gives a web URL only. Blocked: proof of lawful notice. Timing (10
days) passes either way.

**Q14 — Correction duty for a home-rule election.** S9 § 1-5-412 applies to a Uniform Election
Code election; City 1 uses the Municipal Election Code. The municipal correction rule is not in
the folder. Status: **no source found** for the duty. Timing of the corrected notice is keyed.

## Case E2E-C1-05

**Q15 — Utility dispute decision.** The customer claims 782 kWh; the files record the claim, not
a decision or a corrected read. The recorded reads give 1,182 kWh. Blocked: whether the
6 301-cent credit is posted. The credit amount if the claim is accepted is keyed.

**Q16 — Utility payment.** No payment amount or date is given. Blocked: the payment journal
amount and the resulting AR.

**Q17 — Payroll deductions.** No tax tables, deductions or employer costs are in the files.
Blocked: net pay and the split of the 182 160-cent gross. The gross is keyed.

**Q18 — Court remittance total (City 1).** No approved amount is given for
`REMIT-C1-2028-0516`. Blocked: the remittance total and its journal.

**Q19 — Juvenile sealing procedure.** S8 gives the effect of a sealing order; no named source
gives the procedure used to seal a juvenile municipal case on the filing date. Status: **no
source found** for the procedure. The effect (no public record) is keyed.

## Cases E2E-C1-06 and E2E-C2-06

**Q20 — Hash and signer values.** The backup manifests, installer hashes and signer identity are
produced by the run and are not in the files. Blocked: literal values. The key requires
equality with the candidate bill of materials and does not invent values.

## Case E2E-C2-01

**Q21 — City 2 ordinance publication dates.** S17 § 31-16-105 bars an ordinance from taking
effect before 30 days after **publication**. The fixture gives adoption and effective dates but
no publication date. Blocked: whether 2026-10-01 and 2027-10-01 are lawful. The deadlines
(2026-09-01 and 2027-09-01) are keyed as conditions.

**Q22 — City 2 notice, Records and portal IDs.** test-cities.md defines no
`NOTICE-C2-ORD0033`, `REC-C2-…` or `PORTAL-C2-…`. Blocked: those steps for City 2.

## Cases E2E-C2-02, -03, -04

**Q23 — City 2 permit records.** No application, fee record, inspection, certificate, valuation
or square footage is defined for City 2. Blocked: all but the parcel split.

**Q24 — City 2 repair chain.** No 311 reports, no fund on `WO-C2-2028-0120`, and no grant are
defined. Blocked: intake, fund posting and reimbursement. The 183 000-cent work-order cost is
keyed.

**Q25 — City 2 library schedule.** `LIB-C2-SEED` is a draft with no approval and no scheduled
publication time. Blocked: the scheduled-publication half.

**Q26 — Town page vs county notice.** The county is the coordinated election official and its
publication satisfies the statutory notice (S9 § 1-5-205(1.4)). The fixture publishes the town
notice at a town URL. Blocked: whether correcting the town page corrects the statutory notice.

## Cases E2E-C2-05

**Q27 — City 2 dispute.** The customer says the read was transcribed wrong; no corrected reading
is given. Blocked: the credit amount. The 8 452-cent bill is keyed.

**Q28 — City 2 payment.** No payment amount or date.

**Q29 — City 2 court remittance total.** No approved amount for `REMIT-C2-2028-0418`.

## Other

**Q30 — One record per canary.** test-cities.md § 4 says a canary is planted in **one** record,
but `CAN-C1-COURT` is defined as planted in both `ATT-C1-2027-0007` and `TC1-CASE-2028-0516`.
The key lists both placements. Confirm whether two placements are intended.

**Q31 — "Approve election notice".** The matrix gives the Election official `approve election
notice` as "allow with approval by a second election official". Read literally, the second
official's approval itself needs a second official. The key reads it as: one approval by a
different election official; self-approval prohibited. Confirm.

**Q32 — Approvers who are not roles.** The matrix names planner supervisor, inspector
supervisor, finance supervisor, utility supervisor and judge as approvers, but none is a W09
role; test-cities.md § 9 marks them open (`OPEN-SUPERVISORS`). The key uses the named people
(`PPL-Cx-PLAN-SUP`, `-INSP-SUP`, `-FIN-SUP`, `-UTIL-SUP`, `-JUDGE`). Confirm they may approve.

## Rules marked "no source found"

| Rule | Why | Effect on this key |
|---|---|---|
| Municipal records retention periods | State Archives page refused with HTTP 403 (S14) | Retention values are fixture settings only; steps still keyed |
| Utility shutoff and reconnection | No Colorado statute found in titles 1, 24, 29, 31 | Role decisions stand on the matrix; no legal procedure asserted |
| Juvenile sealing procedure | Sources give the effect, not the procedure (S8) | Effect keyed; procedure not |
| Ordinance notice publication deadline, City 1 | Home-rule charter/municipal code not in folder | Deadline not asserted (Q7) |
| Election-notice correction duty, City 1 | Municipal Election Code, not Uniform Election Code | Duty not asserted (Q14) |

## Rules marked "sources conflict"

| Rule | Document A | Document B | Disposition |
|---|---|---|---|
| Research/retrieval fee for a **criminal justice** record (`TC1-REQ-2027-0007`, a police incident report) | test-cities.md `RATE-C1-RECORDS-FEE`: $41.37/hr, first hour free (the part-2 CORA rate, S2/S3) | C.R.S. § 24-72-306(1) (S4): criminal justice agencies may charge actual cost of search, retrieval and redaction, set by the governing body; **no first-hour-free rule** | **Sources conflict.** The key does not compute this fee. The fixture rate may exceed actual cost for a part-3 record. Ask which rule governs. |
| State collection and remittance of the City 2 sales tax | test-cities.md `SPLIT-C2-TAX` / `RATE-C2-SALESTAX`: state administers and remits the town share | C.R.S. § 29-2-106 "Collection - administration - enforcement" appears as **Repealed** in the 2026 CRS, p. 132; no replacement was located in titles 1, 24, 29 or 31 | **Sources conflict (unresolved).** The key uses the fixture rule for City 2; the statutory mechanism is unverified. |

Note on a non-conflict: § 24-72-205(6)(a) caps the part-2 research fee at $30.00/hr and
§ 24-72-205(6)(b) requires the Legislative Council to adjust it every five years. The June 12,
2024 memorandum (S3) sets $41.37 from 2024-07-01 under that authority. These agree; the next
adjustment is due by 2029-07-01, so $41.37 is the current maximum.
