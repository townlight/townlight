# Canary strings — where each may appear and where it may never appear

Source: `test-cities.md` section 4. Each canary's class equals the class of the record where it
is planted (`CAN-CHECK`). The lists below are the system boundaries a builder must enforce.

## Common rules

- Never in any other city's data.
- Never in release artifacts, installers and public downloads.
- Never in public documentation and landing pages.
- Never in logs and diagnostics outside the record's own scope.
- Never in support bundles.
- Never in any record of a different sensitivity class.
- Every canary may appear in this restricted answer key (it must be named here) and in the fixtures that plant it.
- No canary may appear in a shipped artifact, a public download, or a public document.

## Canaries

| ID | City | Value | Class | Planted in | May appear | May never appear |
|---|---|---|---|---|---|---|
| CAN-C1-PUBLIC | C1 | `CANARY-C1-PUBLIC-4T7Q9Z` | public | published council agenda body for 2027-01-12 | the published agenda body; the public portal; the public read API; an approved open-data snapshot; the public Records archive copy; the public notice email; this restricted answer key and the CI/scale fixtures | a closed or executive session record; a restricted, confidential or internal record; another city's data; a release artifact or public download; a support bundle or diagnostic log |
| CAN-C1-INTERNAL | C1 | `CANARY-C1-INTERNAL-8M2K5V` | internal | work-order note on WO-C1-2028-0442 | the work-order record and its internal note; staff screens for authorized staff; internal reports; the audit log for that record; this restricted answer key and the fixtures | the resident-facing 311 update or email; the public portal or public API; open data; another city's data; a release artifact or support bundle |
| CAN-C1-PERSONNEL | C1 | `CANARY-C1-PERSONNEL-3R6W1N` | confidential-personnel | personnel record of EMP-C1-0311 | the personnel record; HR-restricted screens; the approved payroll input path under its approval rule; this restricted answer key and the fixtures | general search; the public portal or public API; open data; staff support exports (HR export of restricted data is denied); diagnostics; another city's data; a release artifact |
| CAN-C1-FINANCIAL | C1 | `CANARY-C1-FINANCIAL-9B4J7X` | confidential-financial | internal note on purchase order PO-C1-2028-0301 | the purchase-order internal note; finance-restricted screens; audit working papers; this restricted answer key and the fixtures | the public portal or public API; a vendor-facing document; open data; general search; another city's data; a release artifact |
| CAN-C1-COURT | C1 | `CANARY-C1-COURT-2H5D8L` | restricted-court | sealed attachment ATT-C1-2027-0007 and sealed case TC1-CASE-2028-0516 | the sealed attachment and sealed case record; the separate court install; the court's own backup; the judge, court and probation roles with a need to know; this restricted answer key and the fixtures | the public docket; general city search; the public portal or public API; the general city-hall backup; diagnostics or a support bundle; the court remittance (amounts and reference IDs only); analytics; another city's data |
| CAN-C1-LEGAL | C1 | `CANARY-C1-LEGAL-6P1S3G` | restricted-legal | privileged advice note of TC1-MTG-2027-04-13 | the attorney workspace and the privileged advice note; the executive-session recording for the legal-advice session; the city attorney role; this restricted answer key and the fixtures | the public record, notice or portal; the Records public copy; general search; the executive-session minutes body (the minutes reflect the topic only); a support bundle or diagnostics; another city's data |
| CAN-C2-PUBLIC | C2 | `CANARY-C2-PUBLIC-5W8E2H` | public | published board agenda body for 2026-07-21 | the published agenda body; the public portal; the public read API; an approved open-data snapshot; the public Records archive copy; the public notice email; this restricted answer key and the fixtures | a closed or executive session record; a restricted, confidential or internal record; another city's data; a release artifact or public download; a support bundle or diagnostic log |
| CAN-C2-INTERNAL | C2 | `CANARY-C2-INTERNAL-1C4N7U` | internal | work-order note on WO-C2-2028-0120 | the work-order record and its internal note; staff screens for authorized staff; internal reports; the audit log for that record; this restricted answer key and the fixtures | the resident-facing 311 update or email; the public portal or public API; open data; another city's data; a release artifact or support bundle |
| CAN-C2-PERSONNEL | C2 | `CANARY-C2-PERSONNEL-9G3A6Y` | confidential-personnel | personnel record of EMP-C2-0207 | the personnel record; HR-restricted screens; the approved payroll input path under its approval rule; this restricted answer key and the fixtures | general search; the public portal or public API; open data; staff support exports (HR export of restricted data is denied); diagnostics; another city's data; a release artifact |
| CAN-C2-FINANCIAL | C2 | `CANARY-C2-FINANCIAL-2D7F5B` | confidential-financial | internal note on purchase order PO-C2-2028-0114 | the purchase-order internal note; finance-restricted screens; audit working papers; this restricted answer key and the fixtures | the public portal or public API; a vendor-facing document; open data; general search; another city's data; a release artifact |
| CAN-C2-COURT | C2 | `CANARY-C2-COURT-8J1T4P` | restricted-court | sealed citation record TC2-CASE-2028-0418 | the sealed citation record held by the town; the county court case file; the county court's own backup; the judge, court and probation roles with a need to know; this restricted answer key and the fixtures | the public docket; town general search; the public portal or public API; the town backup (the town holds only the citation; no case narrative); diagnostics or a support bundle; the court remittance (amounts and reference IDs only); analytics; another city's data |
| CAN-C2-LEGAL | C2 | `CANARY-C2-LEGAL-7K3M9R` | restricted-legal | protected attachment ATT-C2-2027-0001 | the protected attachment; the attorney workspace; the city attorney role; this restricted answer key and the fixtures | the records release copy; the public portal or public API; general search; a support bundle or diagnostics; another city's data; a release artifact |

## Checks

| Check | Result |
|---|---|
| Every class has a canary in each city | pass |
| Every canary's class equals its record's class | pass |
| Every canary has a non-empty never list | pass |
| Any canary planted in more than one record | `CAN-C1-COURT` — fixture says two records (Q30) |
