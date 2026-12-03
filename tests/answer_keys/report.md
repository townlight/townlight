# W11 answer key — report

Written 2026-12-02. State: Colorado. Amounts: integer cents. No code was seen.

## 1. Files written

| File | Contents |
|---|---|
| `E2E-C1-01.md` … `E2E-C1-06.md`, `E2E-C2-01.md` … `E2E-C2-06.md` | Steps and results for the six end-to-end cases, once for City 1 and once for City 2 |
| `E2E-C1-01.json` … `E2E-C2-06.json` | The same results as structured data, one file per case |
| `LEDGER-REF.md`, `LEDGER-REF.json` | The § 5 fixed example with every journal line, plus the six variants V1–V6 |
| `role-results.md`, `role-results.json` | All 100 role-matrix lines, evaluated for both cities (200 results) |
| `canary-results.md`, `canary-results.json` | All 12 canaries, with where each may appear and may never appear |
| `INDEX.csv` | 231 result IDs and their file names; no result |
| `questions.md` | Q1–Q32, plus the "no source found" and "sources conflict" tables |
| `sources/SOURCES.md` | Every source opened, with edition, section and page |
| `sources/` | The downloaded documents and the text conversions used |
| `SHA256SUMS` | Written last, over every deliverable and every source file |

`scope-matrix.md`, `role-matrix.md`, `test-cities.md` and the acceptance plan were read and
not modified. `04-OFFICIAL-SOURCES.md` was followed, including its two known gaps.

## 2. Case 2 check (E2E-C1-02, Parcel to occupied building)

The permit fee is 346,200 cents. Its journals, added line by line:

```
Billing
  Dr Accounts receivable - permit fees   346,200
  Cr Permit fee revenue                          346,200
  debits 346,200 = credits 346,200            balanced

Receipt (if paid at the counter)
  Dr Cash                                346,200
  Cr Accounts receivable - permit fees           346,200
  debits 346,200 = credits 346,200            balanced
```

Fee build-up, also added line by line:

```
base                      5,000
412 x 700               288,400
2,400 x 0.22             52,800
------------------------------
                          346,200  = $3,462.00
```

The check was recomputed from `E2E-C1-02.json`, not copied from the text: the script summed
each journal's debit and credit lines and got 346,200 and 346,200 for both journals.

### Ledger example (item 2) check, for completeness

```
J0  Dr Cash 100,000 / Cr Fund balance            100,000
J1  Dr AR 12,000 / Cr Service revenue             12,000
J2  Dr Cash 10,000 / Cr AR                        10,000
J3  Dr Service revenue 3,000 / Cr AR 2,000 /
    Cr Customer credit payable 1,000               3,000
J4  Dr Customer credit payable 1,000 / Cr Cash     1,000
----------------------------------------------------------
Total debits 126,000 = total credits 126,000       balanced
Cash 100,000+10,000-1,000 = 109,000; AR 0; revenue 120,000-30,000 = 90,000
```

Both were recomputed from the JSON and match the fixed answer: **cash $1,090, net revenue
$90, AR zero, 4 journals for the 4 messages.**

## 3. Answers at a glance

| Case | City 1 | City 2 |
|---|---|---|
| 01 Council decision to public record | $250.00 to 2028-01-31, $310.00 from 2028-02-01; rev 2; closed-session canary absent | $30/$48 per hour from 2026-10-01; $35/$55 from 2027-10-01; effective only if published 30 days earlier (S17) |
| 02 Parcel to occupied building | 22.50 + 17.30 = 39.80 ac; fee 346,200 cents; certificate 2028-09-25 once | 7.00 + 5.40 = 12.40 ac; no permit records exist (Q23) |
| 03 Resident to repair to reimbursement | 465,000 cost; 348,750 grant / 116,250 match | 183,000 cost; no grant defined (Q24) |
| 04 Public services after staff exit | library publishes once with desktop closed; election rev 2 at same URL; 62 / 22 days vs 10-day rule | library schedule missing (Q25); election 34 / 28 days vs 20-day rule |
| 05 Money and privacy | bill 24,014; credit 6,301 if dispute upheld; payroll gross 182,160; remittance amount missing | bill 8,452; zero town revenue; liability = receivable; remittance amount missing |
| 06 Disaster and migration | manifests equal; one registration; data survives uninstall | same, plus pass-through liability = receivable |

Case 2 journal check: **346,200 = 346,200** (billing) and **346,200 = 346,200** (receipt).

## 4. Questions

32 questions are in `questions.md`. They fall into five groups:

1. **Missing amounts** (Q1–Q4, Q15–Q18, Q27–Q29): split shares, bank fees, dispute outcomes,
   payment amounts, payroll deductions, court remittance totals. Each key states the rule and
   the behaviour; none invents an amount.
2. **Missing fixture records** (Q9–Q12, Q22–Q25): plan revision and attachment, a failed
   inspection, an ineligible cost line, a publication inside the outage, and most of the City 2
   permit, repair, library and notice chains.
3. **Unverifiable legal conditions** (Q6, Q7, Q13, Q14, Q19, Q21): posting times, the City 1
   ordinance notice deadline, newspaper publication, the home-rule correction duty, the
   juvenile sealing procedure, and the City 2 publication dates that the 30-day rule depends on.
4. **Identity and fixture defects** (Q5, Q30): an undefined meeting ID in the case chain, and a
   canary planted in two records when the file says one.
5. **Matrix ambiguities** (Q31, Q32): the election-notice approval chain, and approvers named in
   the matrix who are not roles.

Questions that change a number in a key: Q1–Q4 (ledger variants), Q15 (utility credit),
Q17 (net pay), Q18/Q29 (remittance totals), Q21 (City 2 effective dates), Q23/Q24 (City 2
amounts). Questions that change a pass/fail: Q6, Q7, Q12–Q14, Q19, Q21.

## 5. Sources used

Full citations with edition, section and printed page are in `sources/SOURCES.md`.

| ID | Document | Used for |
|---|---|---|
| S1 | C.R.S. 2026 title 24 § 24-72-203(3)(b) | 3-working-day / 7-day inspection rule (context for Records) |
| S2 | C.R.S. 2026 title 24 § 24-72-205(5)–(6) | page fee; research fee; first hour free; five-year adjustment |
| S3 | Legislative Council memo, June 12, 2024 | $41.37 maximum fee from 2024-07-01; policy must be published |
| S4 | C.R.S. 2026 title 24 § 24-72-306(1) | criminal justice record fees: actual cost, no free hour |
| S5 | C.R.S. 2026 title 24 § 24-72-305(5)–(6) | may deny investigation records; written grounds in 72 hours |
| S6 | C.R.S. 2026 title 24 § 24-6-402(2) | 24-hour notice; minutes; executive-session recording, 90 days, not public |
| S7 | C.R.S. 2026 title 24 § 24-6-402(4), (4)(b), (4)(f) | executive session; two-thirds; no formal action |
| S8 | C.R.S. 2026 title 24 § 24-72-703(2)(b) | effect of sealing: no public record exists |
| S9 | C.R.S. 2026 title 1 § 1-5-205, § 1-5-412 | coordinated election notice (20 days); correct errors without delay |
| S10 | C.R.S. 2026 title 31 § 31-10-501 | municipal election notice and polling-place sign (10 days); newspaper |
| S11 | C.R.S. 2026 title 29 § 29-1-103, -108, -603 | budget by fund; appropriations; annual audit |
| S12 | C.R.S. 2026 title 29 § 29-2-105, -107 | sales-tax contents; home-rule powers |
| S13 | Longmont 2025 ACFR, Note 2.A–2.B, PDF pp. 70–72 | fund statements; modified accrual / accrual; **sourced, city report only** |
| S14 | State Archives municipal records page | **not opened**, HTTP 403 |
| S15 | Acceptance plan § 5 | fixed ledger answer (project specification) |
| S16 | GASB GARS | **no text read** (login page) |
| S17 | C.R.S. 2026 title 31 § 31-16-105 | statutory-town ordinance: 30 days after publication |

No news story, blog or memory was used. City documents were used for method only; no Longmont
name, account or amount appears in a key.

## 6. Rules marked "no source found" or "sources conflict"

### No source found

| Rule | Why |
|---|---|
| Municipal records retention periods | State Archives page refused with HTTP 403 (S14); fixture values used as settings only |
| Utility shutoff and reconnection | no Colorado statute found in titles 1, 24, 29, 31 |
| Juvenile sealing procedure | S8 gives the effect, not the procedure |
| Ordinance notice deadline, City 1 (home rule) | charter/municipal code not in the folder |
| Election-notice correction duty, City 1 | Municipal Election Code, not the Uniform Election Code |

### Sources conflict

| Rule | Conflict | Disposition |
|---|---|---|
| Fee for the police incident report in `TC1-REQ-2027-0007` | `RATE-C1-RECORDS-FEE` ($41.37/hr, first hour free — part 2, S2/S3) vs § 24-72-306(1) (criminal justice records: actual cost, no first hour free, S4) | **Sources conflict.** No fee computed; the fixture rate may exceed actual cost for a part-3 record |
| City 2 sales-tax collection | `SPLIT-C2-TAX` (state administers and remits) vs § 29-2-106, shown as **Repealed** in the 2026 CRS, p. 132; no replacement found in the named titles | **Sources conflict (unresolved).** Fixture rule used; statutory mechanism unverified |

One apparent conflict is not one: § 24-72-205(6) caps the part-2 research fee at $30.00/hr and
requires a five-year adjustment; S3 sets $41.37 from 2024-07-01 under that authority. They
agree, and the next adjustment is due by 2029-07-01.

## 7. What was not verified

- No GASB statement text was read (S16 login page). Every accounting treatment is marked
  "sourced, city report only" (S13).
- No municipal records retention manual was opened (S14, HTTP 403).
- Agenda posting times, executive-session vote tallies, newspaper publication, City 2
  ordinance publication dates, and the run-produced hashes and signer identity are not in the
  files; each is an open question, not an assumption.
- The files do not settle several City 2 chains at all (permit, repair/grant, library
  schedule); those results are marked "not fixed by the files" rather than guessed.
