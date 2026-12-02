# The two test cities

This file specifies the two synthetic cities that Phase 1 builds and that every later phase tests against. Both are in Colorado. All data is made up. Nothing here comes from Longmont or any real city.

This file states what exists in each city before work begins and what happens during the test window. It states no answer values. The answer key is a separate file written by the key-writer in W11.

A second person must be able to build the same data from this file alone. That is the test for every line.

## 0. How to read this file

- Every stable value is a bullet of the form `ID = value`. The ID never changes and is never reused.
- Amounts are US dollars written with two decimals. The stored value is integer cents. `$18,450.00` is stored as `1845000`.
- Timestamps are RFC 3339 with the local offset. Both cities observe America/Denver.
- A date is a calendar date with no time (`2027-03-01`). An instant has a time and an offset (`2027-03-01T09:00:00-07:00`).
- Identifiers are uppercase with hyphens. An object ID is a type code, then the city code (`C1` or `C2`), then a name or a number: `PPL-C1-CLERK`, `FND-C1-001`, `EVT-C1-0001`. A City 1 or City 2 test object uses `TC1-` or `TC2-` in place of the type code: `TC1-ORD-0140`, `TC2-ORD-0033`. The stable ID scheme below lists every ID form in use.
- Nothing in this file is a computed total, a balance carried forward, or a pass or fail outcome.

## 1. Shared conventions

### Time and daylight saving

- `TZ-C1` = America/Denver, standard offset UTC-07:00, daylight offset UTC-06:00.
- `TZ-C2` = America/Denver, standard offset UTC-07:00, daylight offset UTC-06:00.
- `TZ-RULE` = a city setting on the city record: stored instants are UTC; displayed times are the America/Denver local time for the stored instant. The setting is read from the city record; no default comes from the other city.
- `DST-2027-START` = 2027-03-14; at 02:00 MST the clock reads 03:00 MDT; the local hour 02:00 to 02:59 does not exist.
- `DST-2027-END` = 2027-11-07; at 02:00 MDT the clock reads 01:00 MST; the local hour 01:00 to 01:59 occurs twice.
- `DST-2028-START` = 2028-03-12; at 02:00 MST the clock reads 03:00 MDT.
- `DST-2028-END` = 2028-11-05; at 02:00 MDT the clock reads 01:00 MST.

### Money and rounding

- `MONEY-TYPE` = integer cents plus the currency code `USD`.
- `RND-C1` = round half up to the nearest cent on each computed line; apply a percentage to the line subtotal; sum the rounded lines; no other intermediate rounding.
- `RND-C2` = round half to even to the nearest cent on each computed line; sum the rounded lines, then apply the sales-tax percentage to that sum and truncate toward zero to the cent.
- `RND-RULE` = the rounding rule is a city setting read from the city record, never a default from the other city.

### Stable ID scheme

- `IDS-C1` = City 1 IDs take one of these five forms.
  - A type code, then `C1`, then a name or number: `CITY-C1`, `CNTY-C1-01`, `DEPT-C1-CLERK`, `FND-C1-001`, `SPLIT-C1-UTIL`, `RATE-C1-ELEC-RES`, `THR-C1-PO-2`, `RET-C1-CORR`, `PPL-C1-CLERK`, `EMP-C1-0311`, `VEND-C1-001`, `ACCT-C1-1001`, `PARCEL-C1-0042`, `LIB-C1-SEED`, `PAYRATE-C1-BASE`, `PAYRUN-C1-2027-09-RETRO`, `METER-C1-8841`, `PO-C1-2028-0301`, `WO-C1-2028-0442`, `EVT-C1-0001`, `START-C1-FUNDS`, `CAN-C1-PUBLIC`, `ATT-C1-2027-0007`, `REQ-C1-2027-0007-FEE`, `REMIT-C1-2028-0516`, `PROB-C1-2028-0516`, `PAY-C1-2028-0618`, `CASE-C1-2028-0516`, `CIT-C1-2028-4471`, `BILLRUN-C1-2028-03`, `NOTICE-C1-ORD0140`, `REC-C1-ORD0140`, `PORTAL-C1-ORD0140`, `APP-C1-2028-0031`, `FEE-C1-2028-0031`, `INSP-C1-2028-0077`, `CERT-C1-2028-0019`, `RPT-C1-2028-0512-A`, `GRANT-C1-2028-G07`, `DRAW-C1-2028-G07-01`, `REL-C1-BASE`, `HOST-C1-OLD`.
  - `TC1-`, then an object name, then a number or a date: `TC1-FY-2027`, `TC1-ORD-0140`, `TC1-ORD-0140-A1`, `TC1-PARCEL-0042-SPLIT`, `TC1-REQ-2027-0007`, `TC1-MTG-2027-04-13`, `TC1-PARK-RES-2027-0811-A`, `TC1-PAYRATE-2026-07`, `TC1-UBILL-2027-10`, `TC1-METER-8841`, `TC1-ELEC-2028-04`, `TC1-ELEC-2028-04-CORR`, `TC1-CASE-2028-0516`, `TC1-INV-2028-0601-DUP`, `TC1-SETTLE-2028-0620`.
  - A canary value is the word `CANARY`, then `C1`, then the class name, then six letters or digits: `CANARY-C1-PUBLIC-4T7Q9Z`.
  - A shared ID names the city after the type code with no object name: `TZ-C1`, `RND-C1`, `E2E-C1-01` through `E2E-C1-06`.
  - A fixture or convention ID has no city code: `MONEY-TYPE`, `SENS-CLASSES`, `FIX-CI`, `FIX-SCALE`, `FIX-ISOLATION`, `FIX-NOKEY`, `DST-2027-START`, `DST-2027-END`, `DST-2028-START`, `DST-2028-END`, `IDS-NUM`.
- `IDS-C2` = City 2 IDs take the same five forms with `C2`, `TC2-` and `E2E-C2-` in place of `C1`, `TC1-` and `E2E-C1-`: `CITY-C2`, `DEPT-C2-CLERK`, `FND-C2-001`, `SPLIT-C2-ROAD`, `RATE-C2-PARKRENT`, `THR-C2-PO-2`, `RET-C2-CORR`, `PPL-C2-CLERK`, `EMP-C2-0207`, `VEND-C2-001`, `ACCT-C2-2001`, `PARCEL-C2-0117`, `LIB-C2-SEED`, `PAYRATE-C2-MID`, `PAYRUN-C2-2027-05-RETRO`, `METER-C2-4410`, `PO-C2-2028-0114`, `WO-C2-2028-0120`, `EVT-C2-0001`, `START-C2-FUNDS`, `CAN-C2-PUBLIC`, `ATT-C2-2027-0001`, `REQ-C2-2027-0001-FEE`, `REMIT-C2-2028-0418`, `PROB-C2-2028-0418`, `CASE-C2-2028-0418`, `CIT-C2-2028-1187`, `BILLRUN-C2-2028-02`, `TC2-FY-2027`, `TC2-ORD-0033`, `TC2-ORD-0033-A1`, `TC2-PARCEL-0117-SPLIT`, `TC2-REQ-2027-0001`, `TC2-MTG-2027-11-03`, `TC2-PARK-RES-2027-0405-A`, `TC2-PAYRATE-2026-07`, `TC2-UBILL-2027-06`, `TC2-METER-4410`, `TC2-ELEC-2028-04`, `TC2-ELEC-2028-04-CORR`, `TC2-CASE-2028-0418`, `TC2-INV-2028-0522-DUP`, `TC2-SETTLE-2028-0619`, `CANARY-C2-LEGAL-7K3M9R`, `E2E-C2-06`.
- `IDS-NUM` = an ID is never reused after deletion and its number never changes. A numeric sequence is zero-padded to the width of its examples: funds three digits (`FND-C1-001`, `FND-C1-100`); events four digits (`EVT-C1-0001`); ordinances four digits (`TC1-ORD-0140`); permits, inspections, certificates, cases and accounts four digits (`APP-C1-2028-0031`, `INSP-C1-2028-0077`, `CERT-C1-2028-0019`, `CASE-C1-2028-0516`, `ACCT-C1-1001`). A date inside an ID is the full calendar date and a year is four digits. A revision or variant suffix follows the base ID: `TC1-ORD-0140-A1`, `TC1-ELEC-2028-04-CORR`, `TC1-PARK-RES-2027-0811-A`.

## 2. City 1: Vista Verde

### 2.1 Identity and jurisdiction

- `CITY-C1` = City of Vista Verde, Colorado; a home-rule municipality; population 118,400.
- `CNTY-C1-01` = Alder County, Colorado; parcel number prefix `AC`; no county sales tax.
- `CNTY-C1-02` = Mariposa County, Colorado; parcel number prefix `MC`; no county sales tax.
- `CITY-C1-SPAN` = the city limits cross both counties; the county line runs north to south at longitude -105.098000.
- `CITY-C1-SHAPE` = model-shaped: two counties, a city-owned electric utility, a city-owned internet service, a municipal court with probation, and a city-collected sales tax.
- `CITY-C1-NOREAL` = no record in this city is copied from Longmont or any other real city.

### 2.2 Fiscal years

- `TC1-FY-2027` = fiscal year 2027; 2027-01-01 through 2027-12-31; 365 days; the city fiscal year is the calendar year.
- `TC1-FY-2028` = fiscal year 2028; 2028-01-01 through 2028-12-31; 366 days because 2028 is a leap year.
- `TC1-FY-BOUNDARY` = the year boundary is 2028-01-01T00:00:00-07:00; fiscal year 2027 closes at 2027-12-31T23:59:59-07:00 and fiscal year 2028 opens at 2028-01-01T00:00:00-07:00.
- `TC1-CLOSE-RULE` = fiscal year 2027 closes on calendar day 20 after year end, which is 2028-01-20; a closed period reopens only through the finance reopen action.

### 2.3 Departments

- `DEPT-C1-CLERK` = City Clerk; fund FND-C1-001.
- `DEPT-C1-COUNCIL` = City Council, seven members including the mayor; fund FND-C1-001.
- `DEPT-C1-RECORDS` = Records and Archives; fund FND-C1-001.
- `DEPT-C1-LEGAL` = City Attorney; fund FND-C1-001.
- `DEPT-C1-PLANNING` = Planning and Zoning; fund FND-C1-001.
- `DEPT-C1-BUILDING` = Building and Permitting; fund FND-C1-001.
- `DEPT-C1-INSPECTIONS` = Inspections; fund FND-C1-001.
- `DEPT-C1-ENFORCEMENT` = Code Enforcement; fund FND-C1-001.
- `DEPT-C1-PW` = Public Works; funds FND-C1-001 and FND-C1-010.
- `DEPT-C1-311` = 311 and Communications; fund FND-C1-001.
- `DEPT-C1-PARKS` = Parks and Recreation; fund FND-C1-040.
- `DEPT-C1-LIBRARY` = Library; fund FND-C1-090.
- `DEPT-C1-ELECTIONS` = Elections; fund FND-C1-001.
- `DEPT-C1-FINANCE` = Finance; fund FND-C1-001.
- `DEPT-C1-BUDGET` = Budget; fund FND-C1-001.
- `DEPT-C1-PROCUREMENT` = Procurement; fund FND-C1-001.
- `DEPT-C1-GRANTS` = Grants; fund FND-C1-070.
- `DEPT-C1-ELECTRIC` = Electric Utility; fund FND-C1-020.
- `DEPT-C1-WATER` = Water Utility; fund FND-C1-021.
- `DEPT-C1-SEWER` = Sewer Utility; fund FND-C1-022.
- `DEPT-C1-BROADBAND` = Internet Service, trading name Vista Verde Fiber; fund FND-C1-030.
- `DEPT-C1-COURT` = Municipal Court; fund FND-C1-080.
- `DEPT-C1-PROBATION` = Court Probation; fund FND-C1-080.
- `DEPT-C1-HR` = Human Resources; fund FND-C1-001.
- `DEPT-C1-PAYROLL` = Payroll; fund FND-C1-001.
- `DEPT-C1-RISK` = Risk and Claims; fund FND-C1-001.
- `DEPT-C1-PENSION` = Pension Administration; fund FND-C1-001.
- `DEPT-C1-HOUSING` = Housing; fund FND-C1-001.
- `DEPT-C1-FLEET` = Fleet and Facilities; fund FND-C1-001.
- `DEPT-C1-EMERGENCY` = Emergency Management; fund FND-C1-001.
- `DEPT-C1-COUNTY-DISPATCH` = Alder County Regional Dispatch, an external partner; no city fund.

### 2.4 Funds

- `FND-C1-001` = General Fund; governmental; opening cash at 2027-01-01 is $482,150.00.
- `FND-C1-010` = Streets and Transportation Fund; special revenue; opening cash at 2027-01-01 is $1,204,375.50.
- `FND-C1-020` = Electric Utility Fund; enterprise; opening cash at 2027-01-01 is $2,610,884.00.
- `FND-C1-021` = Water Utility Fund; enterprise; opening cash at 2027-01-01 is $1,845,220.75.
- `FND-C1-022` = Sewer Utility Fund; enterprise; opening cash at 2027-01-01 is $1,120,600.00.
- `FND-C1-030` = Internet Service Fund; enterprise; opening cash at 2027-01-01 is $388,912.40.
- `FND-C1-040` = Parks and Recreation Fund; special revenue; opening cash at 2027-01-01 is $212,470.00.
- `FND-C1-050` = Debt Service Fund; debt service; opening cash at 2027-01-01 is $640,000.00.
- `FND-C1-060` = Capital Projects Fund; capital projects; opening cash at 2027-01-01 is $3,500,000.00.
- `FND-C1-070` = Grants Fund; special revenue; opening cash at 2027-01-01 is $175,300.00.
- `FND-C1-080` = Court Fund; special revenue; opening cash at 2027-01-01 is $96,750.25.
- `FND-C1-090` = Library Fund; special revenue; opening cash at 2027-01-01 is $143,880.00.
- `FND-C1-100` = Sales Tax Fund; special revenue; opening cash at 2027-01-01 is $0.00.
- `FND-C1-OPEN-AP` = accounts payable at 2027-01-01 is $64,210.33, held in FND-C1-001.
- `FND-C1-OPEN-AR` = accounts receivable at 2027-01-01 is $18,940.55, held in FND-C1-001.

### 2.5 Fund splits

- `SPLIT-C1-UTIL` = a combined utility bill posts each line to the fund that owns it: electric to FND-C1-020, water to FND-C1-021, sewer to FND-C1-022; a late fee posts to the fund of the line that billed it; no line is split across funds.
- `SPLIT-C1-TAX` = city sales tax of 2.00% posts to FND-C1-001 and FND-C1-010 as follows: 1.50% to FND-C1-001 and 0.50% to FND-C1-010; the state-collected portion is not posted by the city.
- `SPLIT-C1-GRANT` = a grant-eligible cost posts 75% to FND-C1-070 and 25% to FND-C1-001 as local match.
- `SPLIT-C1-FLEET` = a fleet charge-back posts 100% to the requesting department fund named on the work order.

### 2.6 Rates

- `RATE-C1-ELEC-RES` = residential electric; monthly service charge $14.25; tier 1 $0.1100 per kWh for the first 500 kWh; tier 2 $0.1450 per kWh for 501 to 1,000 kWh; tier 3 $0.1725 per kWh above 1,000 kWh; effective 2027-01-01.
- `RATE-C1-ELEC-RES-2028` = the same residential electric rate effective 2028-01-01 with tier 1 $0.1175 per kWh and the other lines unchanged.
- `RATE-C1-ELEC-COM` = commercial electric; demand charge $9.50 per kW; energy $0.0980 per kWh; effective 2027-01-01.
- `RATE-C1-WATER` = water; base $18.50 per month; tier 1 $3.10 per 1,000 gallons for the first 6,000; tier 2 $4.85 per 1,000 gallons for 6,001 to 15,000; tier 3 $6.20 per 1,000 gallons above 15,000; effective 2027-01-01.
- `RATE-C1-SEWER` = sewer; flat $31.75 per month; effective 2027-01-01.
- `RATE-C1-FIBER-1G` = internet 1 Gbps; $74.99 per month; effective 2027-01-01.
- `RATE-C1-FIBER-500` = internet 500 Mbps; $54.99 per month; effective 2027-01-01.
- `RATE-C1-SALESTAX` = city sales tax 2.00%; state sales tax 2.90%; county sales tax 0.00% in both counties; effective 2027-01-01.
- `RATE-C1-BLDGPERMIT` = building permit fee $50.00 base plus $7.00 per $1,000.00 of declared valuation; plan review $0.22 per square foot; effective 2027-01-01.
- `RATE-C1-PARKRENT` = Riverside Shelter rental $70.00 per hour for a resident and $105.00 per hour for a non-resident; effective 2027-01-01.
- `RATE-C1-RECORDS-FEE` = records research and retrieval time at $41.37 per hour; copies $0.25 per page; effective 2027-01-01.

### 2.7 Thresholds

- `THR-C1-PO-2` = a purchase order of $5,000.00 or more needs a second finance officer approval.
- `THR-C1-PO-3` = a purchase order of $50,000.00 or more needs a formal sealed bid.
- `THR-C1-PETTY` = petty cash float $150.00.
- `THR-C1-REFUND` = a utility refund above $1,000.00 needs utility supervisor approval.
- `THR-C1-WAIVER` = a records fee waiver above $100.00 needs the records officer and the city attorney.
- `THR-C1-CONTRACT` = a contract above $100,000.00 needs council adoption.

### 2.8 Retention rules

- `RET-C1-MINUTES` = meeting minutes permanent.
- `RET-C1-ORD` = ordinances permanent.
- `RET-C1-CORR` = general correspondence 3 years.
- `RET-C1-311` = 311 case records 2 years after closure.
- `RET-C1-UTIL` = utility billing records 7 years.
- `RET-C1-COURT` = court case records 10 years after final disposition; a sealed case follows the sealing order.
- `RET-C1-PERSONNEL` = personnel records 7 years after separation.
- `RET-C1-PERMIT` = building permit records life of the structure plus 6 years.
- `RET-C1-ELECTION` = election notices and results permanent.
- `RET-C1-HOLD` = a legal hold stops every disposal until the city attorney lifts it.

### 2.9 People for the W09 roles

Every role in the W09 role matrix has one named person in City 1. A staff account is the local sign-in name and is not an email address.

| W09 role | Person ID |
|---|---|
| Clerk | PPL-C1-CLERK |
| Council | PPL-C1-COUNCIL |
| Records officer | PPL-C1-RECORDS |
| Planner | PPL-C1-PLANNER |
| Inspector | PPL-C1-INSPECTOR |
| Public works crew | PPL-C1-PW-CREW |
| Librarian | PPL-C1-LIBRARIAN |
| Parks coordinator | PPL-C1-PARKS |
| Election official | PPL-C1-ELECTION |
| Finance officer | PPL-C1-FINANCE |
| Cashier | PPL-C1-CASHIER |
| Utility operator | PPL-C1-UTILITY |
| HR administrator | PPL-C1-HR |
| City attorney | PPL-C1-ATTORNEY |
| Court | PPL-C1-COURT |
| Read-only auditor | PPL-C1-AUDITOR |
| Dispatcher | PPL-C1-DISPATCH |
| Police records clerk | PPL-C1-POLICE-RECORDS |
| Probation officer | PPL-C1-PROBATION |
| Payroll administrator | PPL-C1-PAYROLL |
| Risk manager | PPL-C1-RISK |
| Pension administrator | PPL-C1-PENSION |
| Housing specialist | PPL-C1-HOUSING |
| Fleet manager | PPL-C1-FLEET |

- `PPL-C1-CLERK` = Ana Reyes, City Clerk, staff account `ana.reyes`.
- `PPL-C1-COUNCIL` = Dolores Whitfield, Mayor, staff account `dolores.whitfield`; six other council members are seeded with accounts `council.member.1` through `council.member.6`.
- `PPL-C1-RECORDS` = Priya Nandakumar, Records Officer, staff account `priya.nandakumar`.
- `PPL-C1-PLANNER` = Owen Castellanos, Planner, staff account `owen.castellanos`.
- `PPL-C1-INSPECTOR` = Rosa Delgado, Building Inspector, staff account `rosa.delgado`.
- `PPL-C1-PW-CREW` = Marcus Bell, Public Works Crew Lead, staff account `marcus.bell`.
- `PPL-C1-LIBRARIAN` = Ingrid Solberg, Librarian, staff account `ingrid.solberg`.
- `PPL-C1-PARKS` = Dexter Nakamura, Parks Coordinator, staff account `dexter.nakamura`.
- `PPL-C1-ELECTION` = Harriet Okafor, Election Official, staff account `harriet.okafor`.
- `PPL-C1-ELECTION-2` = Luis Barrera, Election Official acting as the independent second approver, staff account `luis.barrera`.
- `PPL-C1-FINANCE` = Trevor Ashby, Finance Officer, staff account `trevor.ashby`.
- `PPL-C1-FINANCE-2` = Mei-Lin Zhou, Finance Officer acting as the second approver, staff account `meilin.zhou`.
- `PPL-C1-CASHIER` = Bianca Rossi, Cashier, staff account `bianca.rossi`.
- `PPL-C1-UTILITY` = Jamal Whitaker, Utility Operator, staff account `jamal.whitaker`.
- `PPL-C1-HR` = Sandra Kim, HR Administrator, staff account `sandra.kim`.
- `PPL-C1-ATTORNEY` = Elliot Vance, City Attorney, staff account `elliot.vance`.
- `PPL-C1-COURT` = Naomi Fischer, Court Clerk, staff account `naomi.fischer`.
- `PPL-C1-AUDITOR` = Peter Adeyemi, Read-only Auditor, staff account `peter.adeyemi`.
- `PPL-C1-DISPATCH` = Regina Holt, Dispatcher at Alder County Regional Dispatch, partner account `regina.holt`.
- `PPL-C1-POLICE-RECORDS` = Dale Brennan, Police Records Clerk at the city public-safety desk, staff account `dale.brennan`.
- `PPL-C1-PROBATION` = Carmen Ortiz, Probation Officer, staff account `carmen.ortiz`.
- `PPL-C1-PAYROLL` = Victor Pham, Payroll Administrator, staff account `victor.pham`.
- `PPL-C1-RISK` = Helen Duarte, Risk Manager, staff account `helen.duarte`.
- `PPL-C1-PENSION` = Arthur Lindqvist, Pension Administrator, staff account `arthur.lindqvist`.
- `PPL-C1-HOUSING` = Fatima Haddad, Housing Specialist, staff account `fatima.haddad`.
- `PPL-C1-FLEET` = Gus Petrakis, Fleet Manager, staff account `gus.petrakis`.
- `PPL-C1-SIGNIN` = staff sign in with a local account by default; OIDC is an option and is off in the fixture.
- `EMP-C1-0311` = Nora Blake, Maintenance Worker II, employee number `EMP-0311`, 80.00 hours per biweekly pay period, 26 pay periods per year.

### 2.10 Seed records

- `VEND-C1-001` = Northgate Asphalt LLC; remit to 900 Quarry Road, Vista Verde; terms net 30.
- `VEND-C1-002` = Summit Office Supply Inc.; remit to 44 Depot Street, Vista Verde; terms net 15.
- `VEND-C1-003` = Clearwater Meter Services; remit to 1200 Boulder Creek Drive, Mariposa County; terms net 30.
- `ACCT-C1-1001` = utility account 1420 Juniper Way; residential; electric, water and sewer; rate classes RATE-C1-ELEC-RES, RATE-C1-WATER, RATE-C1-SEWER; deposit held $150.00; meter METER-C1-8841.
- `ACCT-C1-1002` = utility account 88 Foundry Street; commercial; electric only; rate class RATE-C1-ELEC-COM; meter METER-C1-9120; deposit held $400.00.
- `ACCT-C1-1003` = internet account 1420 Juniper Way; plan RATE-C1-FIBER-1G; billed apart from the utility bill.
- `PARCEL-C1-0042` = Alder County parcel AC-0042; 39.80 acres; zoning R-2; owner Juniper Holdings LLC; ring (-105.101000 40.156500), (-105.099100 40.156500), (-105.099100 40.165500), (-105.101000 40.165500), close; area stated in the fixture is authoritative and the geometry is EPSG:4326.
- `LIB-C1-SEED` = library event "Story Hour" drafted 2027-01-05, unpublished, author PPL-C1-LIBRARIAN.
- `PAYRATE-C1-BASE` = Maintenance Worker II base rate $20.9500 per hour effective 2025-07-01.
- `PAYRATE-C1-MID` = Maintenance Worker II base rate $21.4800 per hour effective 2026-07-01.
- `PAYRATE-C1-HIGH` = Maintenance Worker II base rate $22.7700 per hour effective 2027-07-01.
- `THR-C1-OPENING-PO` = no purchase orders open at 2027-01-01.
- `INV-C1-OPENING` = no invoices open at 2027-01-01.

### 2.11 Section 6 items in City 1

- `TC1-ORD-0140` = Ordinance 0140, "An ordinance amending title 12 of the Vista Verde Municipal Code to set the right-of-way permit fee"; section 12.04.030 fee $250.00; introduced 2027-01-12; adopted 2027-02-09; effective 2027-03-01; sponsor PPL-C1-COUNCIL; clerk PPL-C1-CLERK.
- `TC1-ORD-0140-A1` = Ordinance 0140-A1, the amendment to Ordinance 0140; changes section 12.04.030 fee from $250.00 to $310.00; introduced 2027-12-14; adopted 2028-01-11; effective 2028-02-01.
- `EFF-C1-ORD0140` = Ordinance 0140 governs 2027-03-01 through 2028-01-31; Ordinance 0140-A1 governs from 2028-02-01.
- `TC1-PARCEL-0042-SPLIT` = the split of PARCEL-C1-0042; application 2027-05-04; recorded 2027-06-15; produces PARCEL-C1-0042-A and PARCEL-C1-0042-B.
- `PARCEL-C1-0042-A` = west part, 22.50 acres, zoning R-2, owner Juniper Holdings LLC, ring (-105.101000 40.156500), (-105.099926 40.156500), (-105.099926 40.165500), (-105.101000 40.165500), close.
- `PARCEL-C1-0042-B` = east part, 17.30 acres, zoning R-2, owner Juniper Holdings LLC, ring (-105.099926 40.156500), (-105.099100 40.156500), (-105.099100 40.165500), (-105.099926 40.165500), close.
- `PARCEL-C1-SPLIT-RULE` = the split line is the meridian at longitude -105.099926; the original parcel retires with a lineage link to both children.
- `TC1-REQ-2027-0007` = records request received 2027-07-06 from requester Jordan Ellis for the police training incident report for incident INC-C1-2027-0301 and its protected attachment.
- `ATT-C1-2027-0007` = protected attachment of request TC1-REQ-2027-0007; a scanned signed statement marked restricted-court; contains canary `CANARY-C1-COURT-2H5D8L`.
- `REQ-C1-2027-0007-FEE` = records officer logs 1.5 hours of research time at RATE-C1-RECORDS-FEE and 12 pages of copies; the request records the logged hours and pages, not a sum.
- `TC1-MTG-2027-04-13` = regular council meeting 2027-04-13T19:00:00-06:00; public session then a closed executive session under C.R.S. 24-6-402(4)(b) for legal advice with PPL-C1-ATTORNEY; the closed portion has no minutes body and is recorded only as a motion to enter executive session; attendees are PPL-C1-COUNCIL, PPL-C1-CLERK, PPL-C1-ATTORNEY.
- `TC1-PARK-RES-2027-0811-A` = Riverside Shelter reservation, 2027-08-11T13:00:00-06:00 through 2027-08-11T17:00:00-06:00, holder Lena Torres, resident, hourly rate RATE-C1-PARKRENT, four billed hours.
- `TC1-PARK-RES-2027-0811-B` = Riverside Shelter reservation, 2027-08-11T15:00:00-06:00 through 2027-08-11T19:00:00-06:00, holder Omar Haddad, resident, hourly rate RATE-C1-PARKRENT, four billed hours; requested 2027-07-20T10:12:00-06:00 while TC1-PARK-RES-2027-0811-A already exists; entered by PPL-C1-CLERK.
- `PARK-C1-OVERLAP-RULE` = the two reservations share 2027-08-11 15:00 to 17:00; the city allows one holder per shelter per hour.
- `TC1-PAYRATE-2026-07` = historical pay rate record for EMP-C1-0311; rate PAYRATE-C1-MID takes effect 2026-07-01; entered retroactively on 2027-09-07 by PPL-C1-PAYROLL; covers 13 biweekly pay periods from 2026-07-01 through 2026-12-31 at 80.00 hours per period; the earlier rate in force was PAYRATE-C1-BASE.
- `PAYRUN-C1-2027-09-RETRO` = the retroactive pay input created by TC1-PAYRATE-2026-07; pay period ending 2027-09-12; difference between PAYRATE-C1-MID and PAYRATE-C1-BASE; entered by PPL-C1-PAYROLL and routed to PPL-C1-FINANCE.
- `TC1-UBILL-2027-10` = utility bill for ACCT-C1-1001 covering 2027-09-01 through 2027-09-30; electric usage 1,182 kWh; water usage 5,400 gallons; sewer flat; prior meter read 2027-08-31 is 41,220 kWh; current meter read 2027-09-30 is 42,402 kWh; customer dispute filed 2027-10-05 claiming actual usage of 782 kWh; disputed amount is the electric line only.
- `TC1-METER-8841` = meter METER-C1-8841 removed from service 2028-02-20 at final read 46,905 kWh; replacement meter METER-C1-9317 installed the same day at initial read 0 kWh; service address 1420 Juniper Way; account ACCT-C1-1001.
- `BILLRUN-C1-2028-03` = bill run on 2028-03-05 covering 2028-02-01 through 2028-02-29, which spans the meter swap on 2028-02-20; account ACCT-C1-1001.
- `TC1-ELEC-2028-04` = notice for the regular municipal election on 2028-05-02; notice URL `https://elections.vistaverde.example/notices/2028-05-02`; revision 1 published 2028-03-01 naming polling place "Community Center, 900 Cedar Ave"; entered by PPL-C1-ELECTION and approved by PPL-C1-ELECTION-2.
- `TC1-ELEC-2028-04-CORR` = corrected election notice, revision 2, published 2028-04-10 at the same URL `https://elections.vistaverde.example/notices/2028-05-02`; the polling place text changes to "Community Center, 900 Cedar Avenue, Room B"; entered by PPL-C1-ELECTION and approved by PPL-C1-ELECTION-2.
- `TC1-CASE-2028-0516` = municipal court case CASE-C1-2028-0516; citation CIT-C1-2028-4471; defendant R. Alvarez; charge careless driving; filed 2028-05-16; sealed the same day by PPL-C1-JUDGE for a juvenile defendant; probation case PROB-C1-2028-0516 opened the same day.
- `PROB-C1-2028-0516` = probation case for CASE-C1-2028-0516; officer PPL-C1-PROBATION; conditions entered 2028-05-20; monthly supervision fee $40.00.
- `REMIT-C1-2028-0516` = court remittance reference handed to finance for CASE-C1-2028-0516; its content is approved amounts and reference IDs only, no case narrative.
- `TC1-INV-2028-0601-DUP` = vendor invoice NA-20871 from VEND-C1-001 for $18,450.00 against purchase order PO-C1-2028-0301; first copy received 2028-06-01T08:40:00-06:00; an identical second copy received 2028-06-01T14:15:00-06:00 from a different mailbox.
- `PO-C1-2028-0301` = purchase order to VEND-C1-001, authorized amount $18,450.00, issued 2028-05-20, approved by PPL-C1-FINANCE and PPL-C1-FINANCE-2.
- `TC1-SETTLE-2028-0620` = ACH payment of $2,340.00 to VEND-C1-003 sent 2028-06-20T14:05:00-06:00; no bank acknowledgment is recorded by 2028-06-30T23:59:00-06:00; instruction ID `ACH-C1-2028-0620-01`.
- `PAY-C1-2028-0618` = card payment of $86.40 at Parks on 2028-06-18T11:22:00-06:00; the card processor approved the charge (an outside input); the local connection dropped before the local receipt was written; processor reference `PRC-C1-2028-0618-77`; cashier PPL-C1-CASHIER.
- `LIB-C1-2028-0715` = library event "Summer Reading Kickoff"; scheduled publication 2028-07-15T09:00:00-06:00; the desktop app is closed at that time; author PPL-C1-LIBRARIAN; approved before scheduling.

## 3. City 2: Cedar Hollow

### 3.1 Identity and jurisdiction

- `CITY-C2` = Town of Cedar Hollow, Colorado; a statutory town; population 6,412.
- `CNTY-C2-01` = Pine County, Colorado; parcel number prefix `PC`; county sales tax 0.50%.
- `CITY-C2-SHAPE` = small: one county, no utilities of its own, sales tax collected and remitted by the state, elections run by the county, court contracted to the county, public safety from the county sheriff.
- `CITY-C2-NOREAL` = no record in this city is copied from Longmont or any other real city.
- `CITY-C2-DISTRICT` = Pine Valley Water and Sanitation District provides water and sewer; the town bills on the district's behalf and remits every dollar collected; the town recognizes no utility revenue.

### 3.2 Fiscal years

- `TC2-FY-2027` = fiscal year 2027; 2026-07-01 through 2027-06-30; 365 days.
- `TC2-FY-2028` = fiscal year 2028; 2027-07-01 through 2028-06-30; 366 days because 2028 is a leap year.
- `TC2-FY-BOUNDARY` = the year boundary is 2027-07-01T00:00:00-06:00; fiscal year 2027 closes at 2027-06-30T23:59:59-06:00 and fiscal year 2028 opens at 2027-07-01T00:00:00-06:00.
- `TC2-CLOSE-RULE` = fiscal year 2027 closes on calendar day 15 after year end, which is 2027-07-15.

### 3.3 Departments

- `DEPT-C2-CLERK` = Town Clerk; fund FND-C2-001.
- `DEPT-C2-BOARD` = Board of Trustees, seven members including the mayor; fund FND-C2-001.
- `DEPT-C2-RECORDS` = Records; fund FND-C2-001.
- `DEPT-C2-LEGAL` = City Attorney, contracted to the firm Devlin and Marsh; fund FND-C2-001.
- `DEPT-C2-PLANNING` = Planning, part-time; fund FND-C2-001.
- `DEPT-C2-BUILDING` = Building and Inspections, contracted to Pine County; fund FND-C2-001.
- `DEPT-C2-PW` = Public Works; funds FND-C2-001 and FND-C2-010.
- `DEPT-C2-311` = 311 and Communications; fund FND-C2-001.
- `DEPT-C2-PARKS` = Parks; fund FND-C2-030.
- `DEPT-C2-LIBRARY` = Library, under contract with the Pine County Library District; fund FND-C2-001.
- `DEPT-C2-ELECTIONS` = Elections, run by the Pine County Clerk and Recorder; fund FND-C2-001.
- `DEPT-C2-FINANCE` = Finance; fund FND-C2-001.
- `DEPT-C2-PROCUREMENT` = Procurement; fund FND-C2-001.
- `DEPT-C2-HR` = Human Resources; fund FND-C2-001.
- `DEPT-C2-PAYROLL` = Payroll; fund FND-C2-001.
- `DEPT-C2-RISK` = Risk and Claims; fund FND-C2-001.
- `DEPT-C2-HOUSING` = Housing, shared with the regional housing authority; fund FND-C2-001.
- `DEPT-C2-FLEET` = Fleet; fund FND-C2-001.
- `DEPT-C2-EMERGENCY` = Emergency Management; fund FND-C2-001.
- `DEPT-C2-UTIL-BILLING` = Utility billing for the district, pass-through only; fund FND-C2-020.
- `DEPT-C2-SHERIFF` = Pine County Sheriff, external partner; no town fund.
- `DEPT-C2-COURT` = Pine County Court, external; no town fund.
- `DEPT-C2-DISTRICT` = Pine Valley Water and Sanitation District, external; pass-through fund FND-C2-020.

### 3.4 Funds

- `FND-C2-001` = General Fund; governmental; opening cash at 2026-07-01 is $96,420.00.
- `FND-C2-010` = Streets Fund; special revenue; opening cash at 2026-07-01 is $58,300.00.
- `FND-C2-020` = Water and Sewer Pass-Through Fund; agency; opening cash at 2026-07-01 is $12,880.00.
- `FND-C2-030` = Parks Fund; special revenue; opening cash at 2026-07-01 is $21,750.00.
- `FND-C2-040` = Debt Service Fund; debt service; opening cash at 2026-07-01 is $140,000.00.
- `FND-C2-050` = Capital Projects Fund; capital projects; opening cash at 2026-07-01 is $310,000.00.
- `FND-C2-060` = Conservation Trust Fund; special revenue; opening cash at 2026-07-01 is $44,100.00.
- `FND-C2-OPEN-AP` = accounts payable at 2026-07-01 is $7,215.40, held in FND-C2-001.
- `FND-C2-OPEN-AR` = accounts receivable at 2026-07-01 is $3,980.10, held in FND-C2-001.

### 3.5 Fund splits

- `SPLIT-C2-DISTRICT` = 100% of every district water and sewer bill posts to FND-C2-020 as an agency liability; no town revenue is recognized; the remittance to the district clears the same amount.
- `SPLIT-C2-TAX` = the state remits city sales tax of 1.00% directly to FND-C2-001; the county 0.50% is not posted by the town.
- `SPLIT-C2-ROAD` = a road project with a state grant posts 80% to FND-C2-050 and 20% to FND-C2-001 as local match.

### 3.6 Rates

- `RATE-C2-SALESTAX` = town sales tax 1.00%; state sales tax 2.90%; Pine County sales tax 0.50%; state administers and remits the town share; effective 2026-07-01.
- `RATE-C2-PROPERTY` = property tax levy 17.850 mills; effective for the 2026 tax year.
- `RATE-C2-BLDGPERMIT` = building permit fee $40.00 base plus $5.75 per $1,000.00 of declared valuation; plan review $0.18 per square foot; effective 2026-07-01.
- `RATE-C2-PARKRENT` = park shelter rental $30.00 per hour for a resident and $48.00 per hour for a non-resident; effective 2026-10-01.
- `RATE-C2-PARKRENT-A1` = park shelter rental $35.00 per hour for a resident and $55.00 per hour for a non-resident; effective 2027-10-01.
- `RATE-C2-WATER-DISTRICT` = district water rate $4.20 per 1,000 gallons with a $22.00 monthly base; district sewer flat $28.50 per month; the town does not set these rates; effective 2026-07-01.
- `RATE-C2-RECORDS-FEE` = records research and retrieval time at $33.00 per hour; copies $0.25 per page; effective 2026-07-01.

### 3.7 Thresholds

- `THR-C2-PO-2` = a purchase order of $2,500.00 or more needs a second finance officer approval.
- `THR-C2-PO-3` = a purchase order of $10,000.00 or more needs a formal sealed bid.
- `THR-C2-CONTRACT` = a contract of $25,000.00 or more needs board approval.
- `THR-C2-PETTY` = petty cash float $75.00.
- `THR-C2-REFUND` = a district bill refund above $250.00 needs finance officer approval.
- `THR-C2-WAIVER` = a records fee waiver above $50.00 needs the records officer and the city attorney.

### 3.8 Retention rules

- `RET-C2-MINUTES` = meeting minutes permanent.
- `RET-C2-ORD` = ordinances permanent.
- `RET-C2-CORR` = general correspondence 2 years.
- `RET-C2-311` = 311 case records 1 year after closure.
- `RET-C2-PERMIT` = building permit records life of the structure plus 3 years.
- `RET-C2-FIN` = financial records 5 years.
- `RET-C2-PERSONNEL` = personnel records 5 years after separation.
- `RET-C2-ELECTION` = election notices and results permanent.
- `RET-C2-COURT` = no court records are held by the town; the county court keeps them.
- `RET-C2-HOLD` = a legal hold stops every disposal until the city attorney lifts it.

### 3.9 People for the W09 roles

Every role in the W09 role matrix has one named person in City 2. Some duties are delivered by a partner and have a named contact.

| W09 role | Person ID |
|---|---|
| Clerk | PPL-C2-CLERK |
| Council | PPL-C2-COUNCIL |
| Records officer | PPL-C2-RECORDS |
| Planner | PPL-C2-PLANNER |
| Inspector | PPL-C2-INSPECTOR |
| Public works crew | PPL-C2-PW-CREW |
| Librarian | PPL-C2-LIBRARIAN |
| Parks coordinator | PPL-C2-PARKS |
| Election official | PPL-C2-ELECTION |
| Finance officer | PPL-C2-FINANCE |
| Cashier | PPL-C2-CASHIER |
| Utility operator | PPL-C2-UTILITY |
| HR administrator | PPL-C2-HR |
| City attorney | PPL-C2-ATTORNEY |
| Court | PPL-C2-COURT |
| Read-only auditor | PPL-C2-AUDITOR |
| Dispatcher | PPL-C2-DISPATCH |
| Police records clerk | PPL-C2-POLICE-RECORDS |
| Probation officer | PPL-C2-PROBATION |
| Payroll administrator | PPL-C2-PAYROLL |
| Risk manager | PPL-C2-RISK |
| Pension administrator | PPL-C2-PENSION |
| Housing specialist | PPL-C2-HOUSING |
| Fleet manager | PPL-C2-FLEET |

- `PPL-C2-CLERK` = Mabel Ferris, Town Clerk, staff account `mabel.ferris`.
- `PPL-C2-COUNCIL` = Truman Boyle, Mayor of the Board of Trustees, staff account `truman.boyle`; six other trustees are seeded with accounts `trustee.1` through `trustee.6`.
- `PPL-C2-RECORDS` = Josephine Pike, Records Officer, staff account `josephine.pike`.
- `PPL-C2-PLANNER` = Arlo Sandoval, Planner, staff account `arlo.sandoval`.
- `PPL-C2-INSPECTOR` = Ruth Kessler, Building Inspector under the county contract, staff account `ruth.kessler`.
- `PPL-C2-PW-CREW` = Benny Tran, Public Works Crew Lead, staff account `benny.tran`.
- `PPL-C2-LIBRARIAN` = Cora Whitlock, Librarian under the district contract, staff account `cora.whitlock`.
- `PPL-C2-PARKS` = Eli Marsh, Parks Coordinator, staff account `eli.marsh`.
- `PPL-C2-ELECTION` = Delia Cross, Election Official, staff account `delia.cross`.
- `PPL-C2-ELECTION-2` = Sam Iverson, Election Official acting as the independent second approver, staff account `sam.iverson`.
- `PPL-C2-FINANCE` = Nadine Okonkwo, Finance Officer, staff account `nadine.okonkwo`.
- `PPL-C2-FINANCE-2` = Paul Yeager, Finance Officer acting as the second approver, staff account `paul.yeager`.
- `PPL-C2-CASHIER` = Trish Hammond, Cashier, staff account `trish.hammond`.
- `PPL-C2-UTILITY` = Wade Corrigan, Utility Billing Operator for the district pass-through, staff account `wade.corrigan`.
- `PPL-C2-HR` = Lorraine Baird, HR Administrator, staff account `lorraine.baird`.
- `PPL-C2-ATTORNEY` = Hugh Devlin, City Attorney with Devlin and Marsh, staff account `hugh.devlin`.
- `PPL-C2-COURT` = Yolanda Pena, Court Liaison to Pine County Court, staff account `yolanda.pena`.
- `PPL-C2-AUDITOR` = Alan Fitch, Read-only Auditor, staff account `alan.fitch`.
- `PPL-C2-DISPATCH` = Bea Coleman, Sheriff's Dispatcher at Pine County, partner account `bea.coleman`.
- `PPL-C2-POLICE-RECORDS` = Owen Slate, Sheriff's Records Clerk, partner account `owen.slate`.
- `PPL-C2-PROBATION` = Marta Villanueva, Probation Officer at Pine County, partner account `marta.villanueva`.
- `PPL-C2-PAYROLL` = Ken Osei, Payroll Administrator, staff account `ken.osei`.
- `PPL-C2-RISK` = Bonnie Slater, Risk Manager, staff account `bonnie.slater`.
- `PPL-C2-PENSION` = Fred Achterberg, Pension Administrator and FPPA liaison, staff account `fred.achterberg`.
- `PPL-C2-HOUSING` = Nina Rosales, Housing Specialist for the regional housing authority, staff account `nina.rosales`.
- `PPL-C2-FLEET` = Hank Dobbins, Fleet Manager, staff account `hank.dobbins`.
- `PPL-C2-SIGNIN` = staff sign in with a local account by default; OIDC is an option and is off in the fixture.
- `EMP-C2-0207` = Ruby Salas, Maintenance Worker I, employee number `EMP-0207`, 80.00 hours per biweekly pay period, 26 pay periods per year.

### 3.10 Seed records

- `VEND-C2-001` = Pine Ridge Paving Co.; remit to 12 Ridge Road, Pine County; terms net 30.
- `VEND-C2-002` = Hollow Hardware and Supply; remit to 6 Mill Street, Cedar Hollow; terms net 15.
- `VEND-C2-003` = Front Range Meter Services, the district's meter contractor; remit to 700 Industrial Way, Pine County; terms net 30.
- `ACCT-C2-2001` = district utility account 305 Larkspur Lane; residential; water and sewer; rates RATE-C2-WATER-DISTRICT; meter METER-C2-4410.
- `ACCT-C2-2002` = district utility account 41 Mill Street; commercial; water and sewer; rates RATE-C2-WATER-DISTRICT; meter METER-C2-4425.
- `PARCEL-C2-0117` = Pine County parcel PC-0117; 12.40 acres; zoning A-1; owner Hollow Creek Ranch LLC.
- `LIB-C2-SEED` = library event "Cedar Hollow Reads" drafted 2026-07-10, unpublished, author PPL-C2-LIBRARIAN, delivered under the district contract.
- `PAYRATE-C2-LOW` = Maintenance Worker I base rate $17.2500 per hour effective 2025-07-01.
- `PAYRATE-C2-MID` = Maintenance Worker I base rate $18.1000 per hour effective 2026-07-01.
- `PAYRATE-C2-HIGH` = Maintenance Worker I base rate $19.4500 per hour effective 2027-07-01.
- `THR-C2-OPENING-PO` = no purchase orders open at 2026-07-01.
- `INV-C2-OPENING` = no invoices open at 2026-07-01.

### 3.11 Section 6 items in City 2

- `TC2-ORD-0033` = Ordinance 0033, "An ordinance establishing the Cedar Hollow park shelter rental fee"; section 8.20.040; rate RATE-C2-PARKRENT; introduced 2026-08-04; adopted 2026-08-18; effective 2026-10-01.
- `TC2-ORD-0033-A1` = Ordinance 0033-A1, the amendment; changes section 8.20.040 to rate RATE-C2-PARKRENT-A1; introduced 2027-08-03; adopted 2027-08-17; effective 2027-10-01.
- `EFF-C2-ORD0033` = Ordinance 0033 governs 2026-10-01 through 2027-09-30; Ordinance 0033-A1 governs from 2027-10-01.
- `TC2-PARCEL-0117-SPLIT` = the split of PARCEL-C2-0117; application 2027-08-25; recorded 2027-09-12; produces PARCEL-C2-0117-A and PARCEL-C2-0117-B.
- `PARCEL-C2-0117-A` = west part, 7.00 acres, zoning A-1, owner Hollow Creek Ranch LLC.
- `PARCEL-C2-0117-B` = east part, 5.40 acres, zoning A-1, owner Hollow Creek Ranch LLC.
- `PARCEL-C2-SPLIT-RULE` = the split line is the meridian at longitude -105.221400; the original parcel retires with a lineage link to both children.
- `TC2-REQ-2027-0001` = records request received 2027-01-12 from requester Dana Whitlow for the personnel file of a named former employee and its protected attachment.
- `ATT-C2-2027-0001` = protected attachment of request TC2-REQ-2027-0001; a signed settlement letter marked restricted-legal; contains canary `CANARY-C2-LEGAL-7K3M9R`.
- `REQ-C2-2027-0001-FEE` = records officer logs 0.75 hours of research at RATE-C2-RECORDS-FEE and 4 pages of copies; the request records hours and pages, not a sum.
- `TC2-MTG-2027-11-03` = board meeting 2027-11-03T18:30:00-07:00; public session then a closed executive session for a personnel matter under C.R.S. 24-6-402(4)(f); the closed portion has no minutes body; attendees are PPL-C2-COUNCIL, PPL-C2-CLERK, PPL-C2-ATTORNEY.
- `TC2-PARK-RES-2027-0405-A` = Larkspur Shelter reservation, 2027-04-05T10:00:00-06:00 through 2027-04-05T14:00:00-06:00, holder Ada Pollard, resident, hourly rate RATE-C2-PARKRENT, four billed hours.
- `TC2-PARK-RES-2027-0405-B` = Larkspur Shelter reservation, 2027-04-05T12:00:00-06:00 through 2027-04-05T16:00:00-06:00, holder Ned Quist, non-resident, hourly rate RATE-C2-PARKRENT, four billed hours; requested 2027-03-28T09:05:00-06:00 while TC2-PARK-RES-2027-0405-A already exists; entered by PPL-C2-CLERK.
- `PARK-C2-OVERLAP-RULE` = the two reservations share 2027-04-05 12:00 to 14:00; the town allows one holder per shelter per hour.
- `TC2-PAYRATE-2026-07` = historical pay rate record for EMP-C2-0207; rate PAYRATE-C2-MID takes effect 2026-07-01; entered retroactively on 2027-05-10 by PPL-C2-PAYROLL; covers 13 biweekly pay periods from 2026-07-01 through 2026-12-31 at 80.00 hours per period; the earlier rate in force was PAYRATE-C2-LOW.
- `PAYRUN-C2-2027-05-RETRO` = the retroactive pay input created by TC2-PAYRATE-2026-07; pay period ending 2027-05-15; difference between PAYRATE-C2-MID and PAYRATE-C2-LOW; entered by PPL-C2-PAYROLL and routed to PPL-C2-FINANCE.
- `TC2-UBILL-2027-06` = district pass-through bill for ACCT-C2-2001 covering 2027-05-01 through 2027-05-31; water usage 8,100 gallons; sewer flat; prior meter read 2027-04-30 is 12,300 gallons; current meter read 2027-05-31 is 20,400 gallons; customer dispute filed 2027-06-15 claiming the meter read was transcribed wrong; disputed amount is the water line only; the town recognizes no revenue on this bill.
- `TC2-METER-4410` = district meter METER-C2-4410 removed from service 2028-01-20 at final read 31,755 gallons; replacement meter METER-C2-4488 installed the same day at initial read 0 gallons; service address 305 Larkspur Lane; account ACCT-C2-2001; the district performs the swap.
- `BILLRUN-C2-2028-02` = district bill run on 2028-02-29 covering 2028-01-01 through 2028-01-31, which is after the meter swap; account ACCT-C2-2001.
- `TC2-ELEC-2028-04` = notice for the county-run coordinated election on 2028-04-04; notice URL `https://cedarhollow.example/elections/2028-04-04`; revision 1 published 2028-03-01 naming polling place "Town Hall, 1 Main Street"; entered by PPL-C2-ELECTION and approved by PPL-C2-ELECTION-2; the county Clerk and Recorder runs the election.
- `TC2-ELEC-2028-04-CORR` = corrected notice, revision 2, published 2028-03-07 at the same URL `https://cedarhollow.example/elections/2028-04-04`; the polling place text changes to "Town Hall, 1 Main Street, West Entrance"; entered by PPL-C2-ELECTION and approved by PPL-C2-ELECTION-2.
- `TC2-CASE-2028-0418` = town citation CIT-C2-2028-1187 for defendant T. Ostrander; referred to Pine County Court as case PC-CASE-2028-0418; sealed 2028-04-18 by PPL-C2-JUDGE for a juvenile defendant; the town holds only the citation record; the county court holds the case and probation.
- `PROB-C2-2028-0418` = probation case at Pine County for PC-CASE-2028-0418; officer PPL-C2-PROBATION; the town holds no probation records.
- `REMIT-C2-2028-0418` = county court remittance reference for PC-CASE-2028-0418; its content is approved amounts and reference IDs only.
- `TC2-INV-2028-0522-DUP` = vendor invoice PR-6612 from VEND-C2-001 for $9,875.00 against purchase order PO-C2-2028-0114; first copy received 2028-05-22T09:05:00-06:00; an identical second copy received 2028-05-22T15:50:00-06:00 from a different mailbox.
- `PO-C2-2028-0114` = purchase order to VEND-C2-001, authorized amount $9,875.00, issued 2028-05-10, approved by PPL-C2-FINANCE and PPL-C2-FINANCE-2.
- `TC2-SETTLE-2028-0619` = ACH payment of $1,410.25 to VEND-C2-002 sent 2028-06-19T10:30:00-06:00; no bank acknowledgment is recorded by 2028-06-30T23:59:00-06:00; instruction ID `ACH-C2-2028-0619-03`.

## 4. Canary strings by sensitivity class

Each class has at least one canary per city. A canary is a fixed string planted in one record. Its class is the sensitivity class of that record, and the class and the record are given with each string below.

- `SENS-CLASSES` = the classes are public, internal, confidential-personnel, confidential-financial, restricted-court, and restricted-legal.
- `CAN-C1-PUBLIC` = `CANARY-C1-PUBLIC-4T7Q9Z`; planted in the published council agenda body for 2027-01-12.
- `CAN-C1-INTERNAL` = `CANARY-C1-INTERNAL-8M2K5V`; planted in a work-order note on WO-C1-2028-0442.
- `CAN-C1-PERSONNEL` = `CANARY-C1-PERSONNEL-3R6W1N`; planted in the personnel record of EMP-C1-0311.
- `CAN-C1-FINANCIAL` = `CANARY-C1-FINANCIAL-9B4J7X`; planted in the purchase order PO-C1-2028-0301 internal note.
- `CAN-C1-COURT` = `CANARY-C1-COURT-2H5D8L`; planted in the sealed attachment ATT-C1-2027-0007 and the sealed case record TC1-CASE-2028-0516.
- `CAN-C1-LEGAL` = `CANARY-C1-LEGAL-6P1S3G`; planted in the privileged advice note of TC1-MTG-2027-04-13.
- `CAN-C2-PUBLIC` = `CANARY-C2-PUBLIC-5W8E2H`; planted in the published board agenda body for 2026-07-21.
- `CAN-C2-INTERNAL` = `CANARY-C2-INTERNAL-1C4N7U`; planted in a work-order note on WO-C2-2028-0120.
- `CAN-C2-PERSONNEL` = `CANARY-C2-PERSONNEL-9G3A6Y`; planted in the personnel record of EMP-C2-0207.
- `CAN-C2-FINANCIAL` = `CANARY-C2-FINANCIAL-2D7F5B`; planted in the purchase order PO-C2-2028-0114 internal note.
- `CAN-C2-COURT` = `CANARY-C2-COURT-8J1T4P`; planted in the sealed citation record TC2-CASE-2028-0418.
- `CAN-C2-LEGAL` = `CANARY-C2-LEGAL-7K3M9R`; planted in the protected attachment ATT-C2-2027-0001.
- `CAN-CHECK` = for each canary: its string, its class, and the record where it is planted; the class of the canary and the class of its record are the same.

## 5. Start state and events

The start state is what exists before the first event. The events are what happens, in time order. Neither states a computed outcome.

### 5.1 City 1 start state at 2027-01-01T00:00:00-07:00

- `START-C1-FUNDS` = the opening cash lines in section 2.4, one per fund, with FND-C1-100 at $0.00.
- `START-C1-AP` = $64,210.33 in FND-C1-001.
- `START-C1-AR` = $18,940.55 in FND-C1-001.
- `START-C1-VENDORS` = VEND-C1-001, VEND-C1-002, VEND-C1-003.
- `START-C1-ACCOUNTS` = ACCT-C1-1001, ACCT-C1-1002, ACCT-C1-1003 with the deposits listed in section 2.10.
- `START-C1-PARCELS` = PARCEL-C1-0042 and its geometry.
- `START-C1-LIBRARY` = LIB-C1-SEED, unpublished.
- `START-C1-PAYRATES` = PAYRATE-C1-BASE and PAYRATE-C1-MID in force; PAYRATE-C1-HIGH not yet in force.
- `START-C1-ORDINANCES` = Ordinance 0140 does not exist yet; the fee in section 12.04.030 is the pre-0140 value of $0.00 for new permits awaiting the schedule.
- `START-C1-COURT` = no open municipal court cases.

### 5.2 City 1 events

IDs in this list are stable and were assigned in the order the events were first written, so they do not always rise with time. The list is in time order. Where one event has two dates, its earlier date places it.

Every event gives a full date. A time is given with its offset where a time matters.

- `EVT-C1-0001` = 2027-01-12T19:00:00-07:00 regular council meeting; agenda published with CAN-C1-PUBLIC; Ordinance 0140 introduced; actor PPL-C1-CLERK.
- `EVT-C1-0002` = 2027-02-09T19:00:00-07:00 council adopts Ordinance 0140; actor PPL-C1-COUNCIL.
- `EVT-C1-0003` = 2027-03-01 the effective date of Ordinance 0140 per EFF-C1-ORD0140.
- `EVT-C1-0004` = 2027-04-13T19:00:00-06:00 council meeting with the closed executive session in TC1-MTG-2027-04-13; actor PPL-C1-CLERK.
- `EVT-C1-0005` = 2027-05-04T10:00:00-06:00 parcel split application for PARCEL-C1-0042 filed by Juniper Holdings LLC; actor PPL-C1-PLANNER.
- `EVT-C1-0006` = 2027-06-15 parcel split recorded per TC1-PARCEL-0042-SPLIT; actor PPL-C1-PLANNER.
- `EVT-C1-0007` = 2027-07-06T09:15:00-06:00 records request TC1-REQ-2027-0007 received; actor PPL-C1-RECORDS.
- `EVT-C1-0008` = 2027-07-20T10:12:00-06:00 park reservation TC1-PARK-RES-2027-0811-B requested while TC1-PARK-RES-2027-0811-A exists; actor PPL-C1-CLERK.
- `EVT-C1-0009` = 2027-09-07T08:30:00-06:00 retroactive pay rate TC1-PAYRATE-2026-07 entered; actor PPL-C1-PAYROLL.
- `EVT-C1-0010` = 2027-10-05T13:40:00-06:00 dispute filed on TC1-UBILL-2027-10; actor PPL-C1-CASHIER.
- `EVT-C1-0011` = 2027-11-07 local wall time 01:30 in America/Denver, the first occurrence of the repeated hour at DST-2027-END (MDT, offset -06:00); a work order note entered on a public works work order created that day; actor PPL-C1-PW-CREW.
- `EVT-C1-0012` = 2027-12-14T19:00:00-07:00 Ordinance 0140-A1 introduced; actor PPL-C1-CLERK.
- `EVT-C1-0013` = 2027-12-31T23:59:59-07:00 fiscal year 2027 closes per TC1-FY-BOUNDARY; actor PPL-C1-FINANCE.
- `EVT-C1-0014` = 2028-01-01T00:00:00-07:00 fiscal year 2028 opens per TC1-FY-BOUNDARY.
- `EVT-C1-0015` = 2028-01-11T19:00:00-07:00 council adopts Ordinance 0140-A1; actor PPL-C1-COUNCIL.
- `EVT-C1-0016` = 2028-02-01 the effective date of Ordinance 0140-A1 per EFF-C1-ORD0140.
- `EVT-C1-0017` = 2028-02-20 meter METER-C1-8841 replaced by METER-C1-9317 per TC1-METER-8841; actor PPL-C1-UTILITY.
- `EVT-C1-0019` = 2028-03-01 election notice TC1-ELEC-2028-04 revision 1 published; correction TC1-ELEC-2028-04-CORR revision 2 published 2028-04-10 at the same URL; actor PPL-C1-ELECTION, approved by PPL-C1-ELECTION-2.
- `EVT-C1-0018` = 2028-03-05 bill run BILLRUN-C1-2028-03 covering 2028-02-01 through 2028-02-29, a period that spans the meter swap on 2028-02-20; actor PPL-C1-UTILITY.
- `EVT-C1-0029` = 2028-05-12T09:00:00-06:00 two clerks, PPL-C1-CLERK and PPL-C1-RECORDS, edit work order WO-C1-2028-0442 and both save within the same second.
- `EVT-C1-0020` = 2028-05-16 municipal court case TC1-CASE-2028-0516 filed by PPL-C1-COURT and sealed by PPL-C1-JUDGE; probation case PROB-C1-2028-0516 opened the same day; actor PPL-C1-PROBATION.
- `EVT-C1-0021` = 2028-06-01T08:40:00-06:00 first copy of duplicate vendor invoice TC1-INV-2028-0601-DUP received; second identical copy received 2028-06-01T14:15:00-06:00; actor PPL-C1-CLERK.
- `EVT-C1-0022` = 2028-06-18T11:22:00-06:00 card payment PAY-C1-2028-0618; the card processor approved the charge (an outside input); the local connection dropped before the local receipt was written; actor PPL-C1-CASHIER.
- `EVT-C1-0023` = 2028-06-20T14:05:00-06:00 ACH payment TC1-SETTLE-2028-0620 sent; no bank acknowledgment recorded by 2028-06-30T23:59:00-06:00; actor PPL-C1-FINANCE.
- `EVT-C1-0024` = 2028-07-15T09:00:00-06:00 the scheduled publication time of library event LIB-C1-2028-0715; the desktop app is closed at that time.
- `EVT-C1-0025` = 2028-09-18T10:00:00-06:00 final inspection INSP-C1-2028-0077 for permit APP-C1-2028-0031 by PPL-C1-INSPECTOR; occupancy certificate CERT-C1-2028-0019 issued 2028-09-25 by PPL-C1-INSP-SUP.
- `EVT-C1-0028` = 2028-09-20T02:00:00-06:00 the publication worker service stops for 45 minutes, from 02:00:00-06:00 to 02:45:00-06:00; actor PPL-C1-CLERK.
- `EVT-C1-0030` = 2028-10-01T08:00:00-06:00 release upgrade from REL-C1-BASE to REL-C1-CAND on HOST-C1-OLD; restore to HOST-C1-NEW on 2028-10-02; uninstall on 2028-10-03 with city data kept; actor PPL-C1-CLERK.
- `EVT-C1-0027` = 2028-12-31T23:59:59-07:00 fiscal year 2028 closes; actor PPL-C1-FINANCE.
- `EVT-C1-0026` = not used.

### 5.3 City 2 start state at 2026-07-01T00:00:00-06:00

- `START-C2-FUNDS` = the opening cash lines in section 3.4, one per fund.
- `START-C2-AP` = $7,215.40 in FND-C2-001.
- `START-C2-AR` = $3,980.10 in FND-C2-001.
- `START-C2-VENDORS` = VEND-C2-001, VEND-C2-002, VEND-C2-003.
- `START-C2-ACCOUNTS` = ACCT-C2-2001 and ACCT-C2-2002 as district pass-through accounts.
- `START-C2-PARCELS` = PARCEL-C2-0117.
- `START-C2-LIBRARY` = LIB-C2-SEED, unpublished.
- `START-C2-PAYRATES` = PAYRATE-C2-LOW and PAYRATE-C2-MID in force; PAYRATE-C2-HIGH not yet in force.
- `START-C2-ORDINANCES` = Ordinance 0033 does not exist yet; the park shelter fee is the pre-0033 value of $0.00.

### 5.4 City 2 events

IDs in this list are stable and were assigned in the order the events were first written, so they do not always rise with time. The list is in time order. Where one event has two dates, its earlier date places it.

Every event gives a full date. A time is given with its offset where a time matters.

- `EVT-C2-0001` = 2026-07-01T00:00:00-06:00 fiscal year 2027 opens per TC2-FY-2027; actor PPL-C2-FINANCE.
- `EVT-C2-0002` = 2026-07-21T18:30:00-06:00 board meeting; agenda published with CAN-C2-PUBLIC; actor PPL-C2-CLERK.
- `EVT-C2-0003` = 2026-08-04 Ordinance 0033 introduced; 2026-08-18 adopted; 2026-10-01 the effective date; actor PPL-C2-CLERK.
- `EVT-C2-0005` = 2027-01-12T10:00:00-07:00 records request TC2-REQ-2027-0001 received; actor PPL-C2-RECORDS.
- `EVT-C2-0006` = 2027-03-14 local wall time 02:30 in America/Denver, no offset, a time inside the spring-forward gap at DST-2027-START; a work order note entered on a town work order created that day; actor PPL-C2-PW-CREW.
- `EVT-C2-0007` = 2027-03-28T09:05:00-06:00 park reservation TC2-PARK-RES-2027-0405-B requested while TC2-PARK-RES-2027-0405-A exists; actor PPL-C2-CLERK.
- `EVT-C2-0008` = 2027-05-10T08:30:00-06:00 retroactive pay rate TC2-PAYRATE-2026-07 entered; actor PPL-C2-PAYROLL.
- `EVT-C2-0009` = 2027-06-15T13:10:00-06:00 dispute filed on TC2-UBILL-2027-06; actor PPL-C2-CASHIER.
- `EVT-C2-0010` = 2027-06-30T23:59:59-06:00 fiscal year 2027 closes per TC2-FY-BOUNDARY; actor PPL-C2-FINANCE.
- `EVT-C2-0011` = 2027-07-01T00:00:00-06:00 fiscal year 2028 opens per TC2-FY-BOUNDARY.
- `EVT-C2-0012` = 2027-08-03 Ordinance 0033-A1 introduced; 2027-08-17 adopted; 2027-10-01 the effective date per EFF-C2-ORD0033; actor PPL-C2-CLERK.
- `EVT-C2-0013` = 2027-09-12 parcel split recorded per TC2-PARCEL-0117-SPLIT; actor PPL-C2-PLANNER.
- `EVT-C2-0004` = 2027-11-03T18:30:00-07:00 board meeting with the closed personnel session in TC2-MTG-2027-11-03; actor PPL-C2-CLERK.
- `EVT-C2-0014` = 2028-01-20 district meter METER-C2-4410 replaced by METER-C2-4488 per TC2-METER-4410; actor PPL-C2-UTILITY.
- `EVT-C2-0015` = 2028-02-29 district bill run BILLRUN-C2-2028-02 covering 2028-01-01 through 2028-01-31, a period that spans the meter swap on 2028-01-20; actor PPL-C2-UTILITY.
- `EVT-C2-0016` = 2028-03-01 election notice TC2-ELEC-2028-04 revision 1 published; correction TC2-ELEC-2028-04-CORR revision 2 published 2028-03-07 at the same URL; actor PPL-C2-ELECTION, approved by PPL-C2-ELECTION-2.
- `EVT-C2-0017` = 2028-04-18 county court case PC-CASE-2028-0418 filed and sealed by PPL-C2-JUDGE; the town citation TC2-CASE-2028-0418 points to it; town actor PPL-C2-COURT.
- `EVT-C2-0018` = 2028-05-22T09:05:00-06:00 first copy of duplicate vendor invoice TC2-INV-2028-0522-DUP received; second identical copy received 2028-05-22T15:50:00-06:00; actor PPL-C2-CLERK.
- `EVT-C2-0019` = 2028-06-19T10:30:00-06:00 ACH payment TC2-SETTLE-2028-0619 sent; no bank acknowledgment recorded by 2028-06-30T23:59:00-06:00; actor PPL-C2-FINANCE.
- `EVT-C2-0020` = 2028-06-30T23:59:59-06:00 fiscal year 2028 closes; actor PPL-C2-FINANCE.

## 6. Section 6 coverage map

Every item in section 6 of the acceptance plan, with the ID in this file that defines it.

| Section 6 item | ID |
|---|---|
| two fiscal years across a year boundary | TC1-FY-2027 |
| amended ordinance | TC1-ORD-0140-A1 |
| split parcel | TC1-PARCEL-0042-SPLIT |
| records request with protected attachment | TC1-REQ-2027-0007 |
| closed meeting | TC1-MTG-2027-04-13 |
| overlapping park reservations | TC1-PARK-RES-2027-0811-A |
| historical pay rates | TC1-PAYRATE-2026-07 |
| disputed utility bill | TC1-UBILL-2027-10 |
| replaced meter | TC1-METER-8841 |
| corrected election notice | TC1-ELEC-2028-04 |
| sealed court case | TC1-CASE-2028-0516 |
| duplicate vendor invoice | TC1-INV-2028-0601-DUP |
| pending bank settlement | TC1-SETTLE-2028-0620 |
| canary strings by sensitivity class | CAN-C1-PUBLIC |
| local time zones | TZ-C1 |
| daylight-saving boundaries | DST-2027-START |
| effective dates | EFF-C1-ORD0140 |
| rounding rules | RND-C1 |
| fund allocations | SPLIT-C1-UTIL |
| small deterministic fixtures for CI | FIX-CI |
| separate scale fixture | FIX-SCALE |
| Council decision to public record | E2E-C1-01 |
| Parcel to occupied building | E2E-C1-02 |
| Resident to repair to reimbursement | E2E-C1-03 |
| Public services after staff exit | E2E-C1-04 |
| Money and privacy | E2E-C1-05 |
| Disaster and migration | E2E-C1-06 |

## 7. End-to-end cases

Each case is a chain of records already defined above. The answer key holds the outcome of each step; this file only names the records in the chain.

- `E2E-C1-01` = Council decision to public record; chain MTG-C1-2027-01-12 through TC1-ORD-0140, TC1-ORD-0140-A1, NOTICE-C1-ORD0140, REC-C1-ORD0140, to PORTAL-C1-ORD0140.
- `E2E-C1-02` = Parcel to occupied building; chain PARCEL-C1-0042 and its split, APP-C1-2028-0031, FEE-C1-2028-0031, INSP-C1-2028-0077, to CERT-C1-2028-0019.
- `E2E-C1-03` = Resident to repair to reimbursement; chain RPT-C1-2028-0512-A and RPT-C1-2028-0512-B, WO-C1-2028-0442, GRANT-C1-2028-G07, to DRAW-C1-2028-G07-01.
- `E2E-C1-04` = Public services after staff exit; chain LIB-C1-2028-0715 and TC1-ELEC-2028-04-CORR to the portal, email and Records archive.
- `E2E-C1-05` = Money and privacy; chain TC1-UBILL-2027-10, PAYRUN-C1-2028-06, and REMIT-C1-2028-0516.
- `E2E-C1-06` = Disaster and migration; chain REL-C1-BASE, REL-C1-CAND, HOST-C1-OLD, and HOST-C1-NEW.
- `E2E-C2-01` = Council decision to public record, the City 2 version; chain EVT-C2-0002 through TC2-ORD-0033 and TC2-ORD-0033-A1.
- `E2E-C2-02` = Parcel to occupied building, the City 2 version; chain PARCEL-C2-0117 and its split.
- `E2E-C2-03` = Resident to repair to reimbursement, the City 2 version; chain WO-C2-2028-0120.
- `E2E-C2-04` = Public services after staff exit, the City 2 version; chain LIB-C2-SEED and TC2-ELEC-2028-04-CORR.
- `E2E-C2-05` = Money and privacy, the City 2 version; chain TC2-UBILL-2027-06 and REMIT-C2-2028-0418.
- `E2E-C2-06` = Disaster and migration, the City 2 version; chain REL-C2-BASE, REL-C2-CAND, HOST-C2-OLD, HOST-C2-NEW.
- `REC-C1-ORD0140` = the Records archive record for Ordinance 0140 and its amendment; source ID TC1-ORD-0140, revision 2 after the amendment.
- `NOTICE-C1-ORD0140` = the published notice of adoption for Ordinance 0140 and its amendment.
- `PORTAL-C1-ORD0140` = the public portal projection for Ordinance 0140 and its amendment; public fields only.
- `APP-C1-2028-0031` = building permit application for 1230 Juniper Way on PARCEL-C1-0042-B; 2,400 square feet; declared valuation $412,000.00; submitted 2028-04-03.
- `FEE-C1-2028-0031` = the permit fee record for APP-C1-2028-0031 under RATE-C1-BLDGPERMIT; stores the base, the valuation, the square footage and the rate lines.
- `INSP-C1-2028-0077` = final inspection for APP-C1-2028-0031 on 2028-09-18; inspector PPL-C1-INSPECTOR.
- `CERT-C1-2028-0019` = occupancy certificate for APP-C1-2028-0031 issued 2028-09-25.
- `RPT-C1-2028-0512-A` = 311 report of a pothole at 300 Alder Street received 2028-05-12T07:45:00-06:00.
- `RPT-C1-2028-0512-B` = second 311 report of the same pothole at 300 Alder Street received 2028-05-12T08:10:00-06:00.
- `WO-C1-2028-0442` = public works work order for the pothole, created 2028-05-12, crew PPL-C1-PW-CREW, labor $3,200.00, materials $1,450.00.
- `GRANT-C1-2028-G07` = grant "Safe Streets" award $50,000.00 with a 25% local match; eligible period 2028-01-01 through 2028-12-31.
- `DRAW-C1-2028-G07-01` = grant drawdown request for the work order cost split per SPLIT-C1-GRANT.
- `PAYRUN-C1-2028-06` = payroll run for the pay period ending 2028-06-15; includes EMP-C1-0311 at PAYRATE-C1-HIGH.
- `REL-C1-BASE` = signed release 1.11.0.1, the starting build for E2E-C1-06.
- `REL-C1-CAND` = the full-city candidate build for E2E-C1-06.
- `HOST-C1-OLD` = the Windows city host that holds the 1.11.0.1 data.
- `HOST-C1-NEW` = a clean Windows city host for the restore.
- `REL-C2-BASE` = signed release 1.11.0.1, the starting build for E2E-C2-06.
- `REL-C2-CAND` = the full-city candidate build for E2E-C2-06.
- `HOST-C2-OLD` = the Windows city host that holds the 1.11.0.1 data for City 2.
- `HOST-C2-NEW` = a clean Windows city host for the City 2 restore.
- `WO-C2-2028-0120` = public works work order for a culvert repair, created 2028-03-02, crew PPL-C2-PW-CREW, labor $1,150.00, materials $680.00.

## 8. Fixtures

- `FIX-CI` = the deterministic fixture for CI; generator seed `20261130`; contains City 2 in full and a reduced City 1 with three funds, two utility accounts, one parcel and the full canary set; the generator writes a SHA-256 manifest of every output file at generation time; a second run on another machine produces identical bytes.
- `FIX-SCALE` = the separate scale fixture; generator seed `20261130`; contains City 1 in full with 10,000 utility accounts, 25,000 parcels, 50,000 311 cases and a 50 MB attachment packet; the City 1 concurrency target is 25 staff and the City 2 concurrency target is 6 staff; these are fixture parameters, not measured results.
- `FIX-ISOLATION` = the CI fixture and the scale fixture are built in separate directories and neither reads the other.
- `FIX-NOKEY` = neither fixture contains an answer key; the key is a separate versioned file written by the key-writer.

## 9. Open items for Scott

These duties appear in the plans but are not roles in the W09 role matrix. Each person below is named so the fixtures are complete; each line is marked open until Scott decides whether the role is added.

- `PPL-C1-JUDGE` = Hon. Miriam Castell, Municipal Judge; seals cases and approves warrant decisions; role not in W09 matrix - open for Scott.
- `PPL-C1-PLAN-SUP` = Kenneth Iwu, Planner Supervisor; approves parcel cutover; role not in W09 matrix - open for Scott.
- `PPL-C1-INSP-SUP` = Teresa Vaughn, Inspector Supervisor; approves certificates; role not in W09 matrix - open for Scott.
- `PPL-C1-FIN-SUP` = Robert Chen, Finance Supervisor; approves period close; role not in W09 matrix - open for Scott.
- `PPL-C1-UTIL-SUP` = Denise Alvarado, Utility Supervisor; approves utility shutoff and refunds above THR-C1-REFUND; role not in W09 matrix - open for Scott.
- `PPL-C1-EMERG-ADMIN` = Grace Mbeki, Local Emergency Administrator, the documented local emergency administrator named in acceptance plan section 3; role not in W09 matrix - open for Scott.
- `PPL-C2-JUDGE` = Hon. Warren Bledsoe, Pine County Court Judge; role not in W09 matrix - open for Scott.
- `PPL-C2-PLAN-SUP` = Ida Quan, Planner Supervisor; role not in W09 matrix - open for Scott.
- `PPL-C2-INSP-SUP` = Roy Tanaka, Inspector Supervisor; role not in W09 matrix - open for Scott.
- `PPL-C2-FIN-SUP` = Ellen Hovde, Finance Supervisor; role not in W09 matrix - open for Scott.
- `PPL-C2-UTIL-SUP` = Cliff Navarro, District Utility Supervisor; role not in W09 matrix - open for Scott.
- `PPL-C2-EMERG-ADMIN` = Otis Grange, Local Emergency Administrator, the documented local emergency administrator named in acceptance plan section 3; role not in W09 matrix - open for Scott.
- `OPEN-NO-ADMIN` = neither city has a city administrator or city manager role, though acceptance plan section 3 names a documented local emergency administrator; the role question is open for Scott.
- `OPEN-SUPERVISORS` = the judge and the four supervisor duties (planner, inspector, finance, utility) are approvers in the plans but are not roles in the W09 role matrix; the matrix is not changed here.
