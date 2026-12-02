# External-interface matrix

This records each outside system a supported row talks to. It comes from section 7 of the build plan and section 1 of the acceptance plan. Every candidate name is a candidate, not a signed contract. It writes requirements only; it does not claim a vendor is supported.

Section 1 of the acceptance plan says what counts as an integration. Name the counterpart, protocol/version, supported operations, field mapping, permissions, failure semantics and test method. A file exchange can ship as a file exchange. To claim live synchronization, exercise the supported external implementation or provider sandbox. No requirement is satisfied by a mock alone, a catalog switch, a schema, an unexercised menu or a future connector.

| Need | Counterpart (candidate) | Protocol / version | Mode | Supported operations | Status |
|---|---|---|---|---|---|
| Card payments | Stripe test mode | Stripe API | Live to test mode | Park and other card payments with idempotent payment and refund intents. | Candidate; already used in Parks. |
| Bank statements | A standard bank statement file | BAI2 first; camt.053 next | File exchange | Statement import and reconciliation. No bank account needed for tests. | Candidate; format chosen at D13. |
| Payroll deposit and tax filing | Bank deposit format and tax-filing format | To be selected at D18 | File exchange | Direct deposit file out; tax filing out. Payroll itself is built (D18). | Format chosen at D18; Colorado is the state. |
| Library system | An open-source library system, self-hosted | To be named | Live or file per contract | Catalog and availability; authorized patron handoff. | Candidate; a real test installation is required (D09). |
| County parcels | The county's real export format | GeoJSON today; add the county format | File exchange / import | Parcel import, split and merge. | Candidate; Boulder County publishes free parcel downloads and Assessor CSV. |
| Court, dispatch, fire | Named at the row that needs them | To be named at the row | Per contract | Defined at D19, D38, D21. | Colorado is the state. |
| Bank settlement (Parks) | Bank statement fixture | Standard bank statement file | File exchange | Park payment reconciliation to settlement. | Waits for D13. |
| Dispatch and police CAD/RMS | A named external RMS/CAD or the D38/D39 built rows | To be named at the row | Per contract | Citation, status and aggregate exchanges. | Scope set at D38 and D39. |
| Fire/EMS incident reporting | The supported jurisdiction's system | To be named at the row | Per contract | Incident-reporting interface; preplans and hydrant references. | Scope set at D21. |

## Integration rule for every row above

- A row may not claim live synchronization until the supported external implementation or provider sandbox is exercised.
- A row may not claim a specific vendor until that vendor's contract is proven.
- An unavailable mandatory provider blocks that claim, not the whole row.
- Changing an interface's scope needs Scott's recorded decision.
