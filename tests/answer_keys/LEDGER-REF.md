# LEDGER-REF — the fixed ledger example (acceptance plan § 5)

Result ID: **LEDGER-REF** (base) and **LEDGER-REF-V1 … LEDGER-REF-V5** (variants).

## What the specification fixes

Acceptance plan § 5, "Financial example with a fixed answer" (S15):

> A reference fund starts with $1,000 cash and no receivables. Bill $120 in service revenue,
> collect $100, approve a $30 service credit, then refund the resulting $10 customer credit.
> Expected cash is $1,090, net service revenue $90 and AR zero.

The example does not name a fund type. Two facts settle the accounting basis:

- The fund holds service revenue and customer receivables and no restricted assets — the
  ordinary operating case. S13 (Longmont ACFR, Note 2.B, PDF p. 71) reports governmental
  funds on the **modified accrual** basis and proprietary funds on the **accrual** basis.
- For this sequence both bases give the same four entries: the bill is measurable and
  collected well inside the 60-day availability window S13 describes, so revenue is
  recognized at billing either way.

The example is therefore worked as a **governmental operating fund, modified accrual**
(S13, "sourced, city report only"; S16 records that no GASB text was read).

Account numbers are **not** used. 04-OFFICIAL-SOURCES.md known gap 2 records that no
official standard list of accounts was obtained, and the account list is a city setting.
Accounts below are named, with their type, so a builder can map them to any chart.

Rounding: every amount is exact cents. No rounding is applied (RND-C1 and RND-C2 are not
triggered).

## Opening position (not one of the four messages)

| # | Account | Type | Debit | Credit |
|---|---|---|---:|---:|
| J0 | Cash | asset | 100 000 | |
| J0 | Fund balance — beginning | fund balance | | 100 000 |

Cash 1,000.00; AR 0.00; revenue 0.00.

## The four messages, one journal each

Amounts in integer cents.

### J1 — Bill $120.00 of service revenue

| Line | Account | Type | Debit | Credit |
|---|---|---|---:|---:|
| 1 | Accounts receivable | asset | 12 000 | |
| 2 | Service revenue | revenue | | 12 000 |

Rule: a billed charge is measurable at billing (S13, Note 2.B, PDF p. 71: revenue
recognized when measurable and available; 60-day availability). Debits = credits = 12 000.

### J2 — Collect $100.00

| Line | Account | Type | Debit | Credit |
|---|---|---|---:|---:|
| 1 | Cash | asset | 10 000 | |
| 2 | Accounts receivable | asset | | 10 000 |

Rule: collection converts a receivable to cash; revenue is not recognized again
(S13, Note 2.B). Debits = credits = 10 000.

### J3 — Approve a $30.00 service credit

The credit exceeds the $20.00 still receivable, so $10.00 of it is a refundable customer
credit (a liability), not a negative receivable.

| Line | Account | Type | Debit | Credit |
|---|---|---|---:|---:|
| 1 | Service revenue (contra: service credits) | revenue | 3 000 | |
| 2 | Accounts receivable | asset | | 2 000 |
| 3 | Customer credit payable | liability | | 1 000 |

Rule: a credit allowed to a customer reduces the revenue previously billed; it is not an
expense. The part that cannot be applied to an open receivable is owed to the customer.
Debits = credits = 3 000.

Why net revenue is $90: 120.00 billed − 30.00 credited = 90.00. The specification's
"$90 net service revenue" confirms the contra-revenue treatment (S15).

### J4 — Refund the $10.00 customer credit

| Line | Account | Type | Debit | Credit |
|---|---|---|---:|---:|
| 1 | Customer credit payable | liability | 1 000 | |
| 2 | Cash | asset | | 1 000 |

Rule: paying the credit settles the liability; revenue is unchanged. Debits = credits = 1 000.

## Closing position after four messages

| Account | Amount |
|---|---:|
| Cash | 109 000 |
| Accounts receivable | 0 |
| Customer credit payable | 0 |
| Service revenue (net) | 9 000 |
| Fund balance — beginning | 100 000 |

Expected results, all three met:

- cash $1,090.00 = 109 000 cents;
- net service revenue $90.00 = 9 000 cents;
- AR zero = 0 cents.

## Proof that every journal balances

| Journal | Debits | Credits |
|---|---:|---:|
| J0 | 100 000 | 100 000 |
| J1 | 12 000 | 12 000 |
| J2 | 10 000 | 10 000 |
| J3 | 3 000 | 3 000 |
| J4 | 1 000 | 1 000 |
| **Total** | **126 000** | **126 000** |

Accounting equation after J4: assets 109 000 = liabilities 0 + fund balance 100 000 +
revenue 9 000.

Journal count: **4 posted journals for the 4 messages** (J1–J4), plus the opening entry J0,
which is not a message. A replay of the same four messages must not create a fifth journal:
each message carries an idempotency key; a repeated key returns the existing journal.

## Variants (same paragraph of acceptance plan § 5)

The plan says: "Repeat with fund splits, a closed-period reversal, bank fee, NSF return and a
payment accepted by the processor while the local connection drops. Track an unconfirmed
settlement until the statement or provider acknowledgment resolves it."

The files fix the **behaviour** of each variant. They do **not** give every amount. Where an
amount is missing, the key states the behaviour and marks the amount **not fixed by the
files**; it does not invent one. The questions are Q1–Q4 in `questions.md`.

### LEDGER-REF-V1 — fund splits

Rule: a split posts each line to the fund that owns it, and no journal line is split across
funds (SPLIT-C1-UTIL; the same principle as SPLIT-C1-TAX and SPLIT-C1-GRANT). Each fund's
journal must balance on its own; the combined debits and credits must each still total
126 000.

Expected result: if the $120.00 bill is split between two funds in shares *x* and
(120.00 − *x*):

| Fund | Debit AR | Credit revenue |
|---|---:|---:|
| Fund A | *x* | *x* |
| Fund B | 12 000 − *x* | 12 000 − *x* |

The credit and refund follow the same fund proportion, so each fund ends with AR zero and
cash equal to its own net revenue plus its opening balance. Total cash stays 109 000 and total
net revenue stays 9 000.

**Not fixed:** the files give no split percentage for the reference fund, so *x* cannot be
computed. Q1.

### LEDGER-REF-V2 — closed-period reversal

Rule: a posted journal is immutable; a closed period is corrected by a reversing journal in
an open period, never by editing the closed entry (acceptance plan § 5, "close month/year and
reverse in an open period"; § 6 failure rules).

Worked on J1 (the $120.00 bill), which is in a closed period:

| Line | Account | Debit | Credit |
|---|---|---|---:|---:|
| 1 | Service revenue | 12 000 | |
| 2 | Accounts receivable | | 12 000 |

Expected result: the closed period's trial balance is unchanged; the reversal appears in the
next open period with a new journal number and the open date; journal count rises by one; the
two journals net to zero across periods. If the bill was already collected and credited, the
reversal of J1 alone leaves the AR control out of agreement, so the reversal must cover the
whole message set (J1–J4) or the remaining AR must be reversed too. The files do not say which
entry is reversed → Q2.

### LEDGER-REF-V3 — bank fee

Rule: a bank fee is an expense of the fund, posted separately; it does not change revenue or
AR (S13, Note 2.B: expenditures recorded when the liability is incurred).

| Line | Account | Debit | Credit |
|---|---|---|---:|---:|
| 1 | Bank fees expense | *f* | |
| 2 | Cash | | *f* |

Expected result: cash falls by *f* from 109 000; net revenue stays 9 000; AR stays 0.
**Not fixed:** no fee amount is given. Q3.

### LEDGER-REF-V4 — NSF return of the $100.00 deposit

Rule: the bank's return reverses the deposit; the receivable comes back. The returned amount
is the J2 deposit, $100.00 (10 000 cents). Any bank return fee is a separate charge as in V3.

| Line | Account | Debit | Credit |
|---|---|---|---:|---:|
| 1 | Accounts receivable | 10 000 | |
| 2 | Cash | | 10 000 |

Expected result: cash 109 000 − 10 000 = 99 000 ($990.00); AR 0 + 10 000 = 10 000 ($100.00);
net revenue still 9 000. Check: assets 99 000 + 10 000 = 109 000 = fund balance 100 000 +
revenue 9 000. The customer credit and refund already paid are unaffected; if the customer
never pays, the $100.00 is a collectible receivable or a later write-off, and the write-off is
an expense, not a revenue change. **Not fixed:** any bank return fee is not given (Q4).

### LEDGER-REF-V5 — processor approved while the local connection dropped

Fixture instance: `PAY-C1-2028-0618`, card payment of $86.40 (8 640 cents) at Parks on
2028-06-18T11:22:00-06:00; the processor approved (reference `PRC-C1-2028-0618-77`) and the
local connection dropped before the local receipt was written.

Rule (acceptance plan § 3, offline row; § 5 last sentence): an approved charge is not
"settled" because an instruction was sent or because the local side lost the reply. The item
is held as an **unconfirmed settlement** until the statement or the provider acknowledgment
resolves it. No cash and no revenue are posted from the local side while the receipt is
missing.

Expected result:

1. At 2028-06-18T11:22 the payment is `pending / processor-approved, local record missing`.
   Cash 109 000, AR 0, revenue 9 000 are **unchanged**; no journal is posted.
2. Staff can see the item and its processor reference. A retry must not charge the card twice;
   the retry is matched by `PRC-C1-2028-0618-77`.
3. On the processor acknowledgment or the bank statement showing the $86.40, post one journal:

| Line | Account | Debit | Credit |
|---|---|---|---:|---:|
| 1 | Cash | 8 640 | |
| 2 | Accounts receivable (or the Parks receipt revenue line) | | 8 640 |

and set the status to `settled` only then.
4. If the statement never shows it, the item stays unconfirmed and is reported as such; it is
   never written off silently.

### LEDGER-REF-V6 — ACH sent with no acknowledgment (tracking an unconfirmed settlement)

Fixture instance: `TC1-SETTLE-2028-0620`, ACH of $2,340.00 (234 000 cents) sent
2028-06-20T14:05:00-06:00; no bank acknowledgment by 2028-06-30T23:59:00-06:00; instruction
ID `ACH-C1-2028-0620-01`.

Rule: a disbursement instruction is posted as issued, but its **settlement status is
`unconfirmed`**, not settled. It is an outstanding item in the bank reconciliation until the
statement or a provider acknowledgment clears it (acceptance plan § 5; § 3 "payment
settlement never claims success prematurely").

Expected result: book cash is reduced by 234 000 on issue; the item is listed as outstanding /
unconfirmed at 2028-06-30; the reconciliation does not show it cleared; a signed release does
not report it settled. On acknowledgment, the outstanding flag clears with no new journal.
