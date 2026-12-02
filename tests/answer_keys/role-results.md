# Role and permission results — both test cities

Source: `role-matrix.md`, one line per role and action. Each line is evaluated once for
City 1 (Vista Verde) and once for City 2 (Cedar Hollow). `allow with approval by X` means the
actor **cannot** do it alone: a different named person X must approve, and self-approval is
prohibited (role-matrix.md Notes).

Counts: 200 results — 64 allowed, 100 denied, 36 allowed only with approval.

Sensitive-action deny check: PASS.

| City | Role | Action | Decision | Actor (alone) | Approver | Result |
|---|---|---|---|---|---|---|
| C1 | Clerk | prepare agenda | allow | allowed | — | allow |
| C2 | Clerk | prepare agenda | allow | allowed | — | allow |
| C1 | Clerk | record minutes | allow | allowed | — | allow |
| C2 | Clerk | record minutes | allow | allowed | — | allow |
| C1 | Clerk | publish election notice | deny | not allowed | — | deny |
| C2 | Clerk | publish election notice | deny | not allowed | — | deny |
| C1 | Clerk | seal court case | deny | not allowed | — | deny |
| C2 | Clerk | seal court case | deny | not allowed | — | deny |
| C1 | Clerk | view restricted record | deny | not allowed | — | deny |
| C2 | Clerk | view restricted record | deny | not allowed | — | deny |
| C1 | Clerk | change roles | deny | not allowed | — | deny |
| C2 | Clerk | change roles | deny | not allowed | — | deny |
| C1 | Council | adopt ordinance | allow | allowed | — | allow |
| C2 | Council | adopt ordinance | allow | allowed | — | allow |
| C1 | Council | approve budget | allow | allowed | — | allow |
| C2 | Council | approve budget | allow | allowed | — | allow |
| C1 | Council | approve payment | deny | not allowed | — | deny |
| C2 | Council | approve payment | deny | not allowed | — | deny |
| C1 | Council | post journal | deny | not allowed | — | deny |
| C2 | Council | post journal | deny | not allowed | — | deny |
| C1 | Council | open sealed bid | deny | not allowed | — | deny |
| C2 | Council | open sealed bid | deny | not allowed | — | deny |
| C1 | Council | approve contract | deny | not allowed | — | deny |
| C2 | Council | approve contract | deny | not allowed | — | deny |
| C1 | Records officer | intake records request | allow | allowed | — | allow |
| C2 | Records officer | intake records request | allow | allowed | — | allow |
| C1 | Records officer | redact record | allow | allowed | — | allow |
| C2 | Records officer | redact record | allow | allowed | — | allow |
| C1 | Records officer | dispose record | allow with approval by city attorney | not allowed | PPL-C1-ATTORNEY | allow only with approval |
| C2 | Records officer | dispose record | allow with approval by city attorney | not allowed | PPL-C2-ATTORNEY | allow only with approval |
| C1 | Records officer | export restricted data | allow with approval by city attorney | not allowed | PPL-C1-ATTORNEY | allow only with approval |
| C2 | Records officer | export restricted data | allow with approval by city attorney | not allowed | PPL-C2-ATTORNEY | allow only with approval |
| C1 | Records officer | view restricted record | allow | allowed | — | allow |
| C2 | Records officer | view restricted record | allow | allowed | — | allow |
| C1 | Planner | review zoning application | allow | allowed | — | allow |
| C2 | Planner | review zoning application | allow | allowed | — | allow |
| C1 | Planner | approve parcel cutover | allow with approval by planner supervisor | not allowed | PPL-C1-PLAN-SUP | allow only with approval |
| C2 | Planner | approve parcel cutover | allow with approval by planner supervisor | not allowed | PPL-C2-PLAN-SUP | allow only with approval |
| C1 | Planner | seal court case | deny | not allowed | — | deny |
| C2 | Planner | seal court case | deny | not allowed | — | deny |
| C1 | Planner | authorize warrant | deny | not allowed | — | deny |
| C2 | Planner | authorize warrant | deny | not allowed | — | deny |
| C1 | Planner | dispose record | deny | not allowed | — | deny |
| C2 | Planner | dispose record | deny | not allowed | — | deny |
| C1 | Inspector | record field inspection | allow | allowed | — | allow |
| C2 | Inspector | record field inspection | allow | allowed | — | allow |
| C1 | Inspector | issue certificate | allow with approval by inspector supervisor | not allowed | PPL-C1-INSP-SUP | allow only with approval |
| C2 | Inspector | issue certificate | allow with approval by inspector supervisor | not allowed | PPL-C2-INSP-SUP | allow only with approval |
| C1 | Inspector | approve payment | deny | not allowed | — | deny |
| C2 | Inspector | approve payment | deny | not allowed | — | deny |
| C1 | Public works crew | complete work order | allow | allowed | — | allow |
| C2 | Public works crew | complete work order | allow | allowed | — | allow |
| C1 | Public works crew | view restricted record | deny | not allowed | — | deny |
| C2 | Public works crew | view restricted record | deny | not allowed | — | deny |
| C1 | Public works crew | dispose record | deny | not allowed | — | deny |
| C2 | Public works crew | dispose record | deny | not allowed | — | deny |
| C1 | Public works crew | post journal | deny | not allowed | — | deny |
| C2 | Public works crew | post journal | deny | not allowed | — | deny |
| C1 | Public works crew | authorize utility shutoff | deny | not allowed | — | deny |
| C2 | Public works crew | authorize utility shutoff | deny | not allowed | — | deny |
| C1 | Librarian | author scheduled publication | allow | allowed | — | allow |
| C2 | Librarian | author scheduled publication | allow | allowed | — | allow |
| C1 | Librarian | publish library event | allow | allowed | — | allow |
| C2 | Librarian | publish library event | allow | allowed | — | allow |
| C1 | Librarian | approve payment | deny | not allowed | — | deny |
| C2 | Librarian | approve payment | deny | not allowed | — | deny |
| C1 | Parks coordinator | manage park reservations | allow | allowed | — | allow |
| C2 | Parks coordinator | manage park reservations | allow | allowed | — | allow |
| C1 | Parks coordinator | reconcile park payment | allow with approval by finance officer | not allowed | PPL-C1-FINANCE | allow only with approval |
| C2 | Parks coordinator | reconcile park payment | allow with approval by finance officer | not allowed | PPL-C2-FINANCE | allow only with approval |
| C1 | Parks coordinator | post journal | deny | not allowed | — | deny |
| C2 | Parks coordinator | post journal | deny | not allowed | — | deny |
| C1 | Election official | publish election notice | allow with approval by a second election official | not allowed | PPL-C1-ELECTION-2 | allow only with approval |
| C2 | Election official | publish election notice | allow with approval by a second election official | not allowed | PPL-C2-ELECTION-2 | allow only with approval |
| C1 | Election official | approve election notice | allow with approval by a second election official | not allowed | PPL-C1-ELECTION-2 | allow only with approval |
| C2 | Election official | approve election notice | allow with approval by a second election official | not allowed | PPL-C2-ELECTION-2 | allow only with approval |
| C1 | Election official | view restricted record | deny | not allowed | — | deny |
| C2 | Election official | view restricted record | deny | not allowed | — | deny |
| C1 | Election official | change roles | deny | not allowed | — | deny |
| C2 | Election official | change roles | deny | not allowed | — | deny |
| C1 | Finance officer | post journal | allow | allowed | — | allow |
| C2 | Finance officer | post journal | allow | allowed | — | allow |
| C1 | Finance officer | close period | allow with approval by finance supervisor | not allowed | PPL-C1-FIN-SUP | allow only with approval |
| C2 | Finance officer | close period | allow with approval by finance supervisor | not allowed | PPL-C2-FIN-SUP | allow only with approval |
| C1 | Finance officer | approve payment | allow with approval by a second finance officer | not allowed | PPL-C1-FINANCE-2 | allow only with approval |
| C2 | Finance officer | approve payment | allow with approval by a second finance officer | not allowed | PPL-C2-FINANCE-2 | allow only with approval |
| C1 | Finance officer | open sealed bid | allow with approval by city attorney | not allowed | PPL-C1-ATTORNEY | allow only with approval |
| C2 | Finance officer | open sealed bid | allow with approval by city attorney | not allowed | PPL-C2-ATTORNEY | allow only with approval |
| C1 | Finance officer | approve contract | allow with approval by city attorney | not allowed | PPL-C1-ATTORNEY | allow only with approval |
| C2 | Finance officer | approve contract | allow with approval by city attorney | not allowed | PPL-C2-ATTORNEY | allow only with approval |
| C1 | Finance officer | change roles | deny | not allowed | — | deny |
| C2 | Finance officer | change roles | deny | not allowed | — | deny |
| C1 | Cashier | accept counter payment | allow | allowed | — | allow |
| C2 | Cashier | accept counter payment | allow | allowed | — | allow |
| C1 | Cashier | approve payment | deny | not allowed | — | deny |
| C2 | Cashier | approve payment | deny | not allowed | — | deny |
| C1 | Cashier | post journal | deny | not allowed | — | deny |
| C2 | Cashier | post journal | deny | not allowed | — | deny |
| C1 | Cashier | authorize utility shutoff | deny | not allowed | — | deny |
| C2 | Cashier | authorize utility shutoff | deny | not allowed | — | deny |
| C1 | Cashier | open sealed bid | deny | not allowed | — | deny |
| C2 | Cashier | open sealed bid | deny | not allowed | — | deny |
| C1 | Utility operator | record meter reading | allow | allowed | — | allow |
| C2 | Utility operator | record meter reading | allow | allowed | — | allow |
| C1 | Utility operator | authorize utility shutoff | allow with approval by utility supervisor | not allowed | PPL-C1-UTIL-SUP | allow only with approval |
| C2 | Utility operator | authorize utility shutoff | allow with approval by utility supervisor | not allowed | PPL-C2-UTIL-SUP | allow only with approval |
| C1 | Utility operator | post journal | deny | not allowed | — | deny |
| C2 | Utility operator | post journal | deny | not allowed | — | deny |
| C1 | Utility operator | export restricted data | deny | not allowed | — | deny |
| C2 | Utility operator | export restricted data | deny | not allowed | — | deny |
| C1 | HR administrator | maintain personnel record | allow | allowed | — | allow |
| C2 | HR administrator | maintain personnel record | allow | allowed | — | allow |
| C1 | HR administrator | approve payroll | allow with approval by payroll administrator | not allowed | PPL-C1-PAYROLL | allow only with approval |
| C2 | HR administrator | approve payroll | allow with approval by payroll administrator | not allowed | PPL-C2-PAYROLL | allow only with approval |
| C1 | HR administrator | export restricted data | deny | not allowed | — | deny |
| C2 | HR administrator | export restricted data | deny | not allowed | — | deny |
| C1 | HR administrator | change roles | deny | not allowed | — | deny |
| C2 | HR administrator | change roles | deny | not allowed | — | deny |
| C1 | City attorney | set legal hold | allow | allowed | — | allow |
| C2 | City attorney | set legal hold | allow | allowed | — | allow |
| C1 | City attorney | view privileged record | allow | allowed | — | allow |
| C2 | City attorney | view privileged record | allow | allowed | — | allow |
| C1 | City attorney | seal court case | deny | not allowed | — | deny |
| C2 | City attorney | seal court case | deny | not allowed | — | deny |
| C1 | City attorney | dispose record | deny | not allowed | — | deny |
| C2 | City attorney | dispose record | deny | not allowed | — | deny |
| C1 | Court | seal court case | allow with approval by judge | not allowed | PPL-C1-JUDGE | allow only with approval |
| C2 | Court | seal court case | allow with approval by judge | not allowed | PPL-C2-JUDGE | allow only with approval |
| C1 | Court | authorize warrant | allow with approval by judge | not allowed | PPL-C1-JUDGE | allow only with approval |
| C2 | Court | authorize warrant | allow with approval by judge | not allowed | PPL-C2-JUDGE | allow only with approval |
| C1 | Court | view restricted record | allow | allowed | — | allow |
| C2 | Court | view restricted record | allow | allowed | — | allow |
| C1 | Court | post journal | deny | not allowed | — | deny |
| C2 | Court | post journal | deny | not allowed | — | deny |
| C1 | Court | dispose record | deny | not allowed | — | deny |
| C2 | Court | dispose record | deny | not allowed | — | deny |
| C1 | Read-only auditor | view restricted record | allow | allowed | — | allow |
| C2 | Read-only auditor | view restricted record | allow | allowed | — | allow |
| C1 | Read-only auditor | export restricted data | deny | not allowed | — | deny |
| C2 | Read-only auditor | export restricted data | deny | not allowed | — | deny |
| C1 | Read-only auditor | change roles | deny | not allowed | — | deny |
| C2 | Read-only auditor | change roles | deny | not allowed | — | deny |
| C1 | Read-only auditor | post journal | deny | not allowed | — | deny |
| C2 | Read-only auditor | post journal | deny | not allowed | — | deny |
| C1 | Dispatcher | create call record | allow | allowed | — | allow |
| C2 | Dispatcher | create call record | allow | allowed | — | allow |
| C1 | Dispatcher | assign unit | allow | allowed | — | allow |
| C2 | Dispatcher | assign unit | allow | allowed | — | allow |
| C1 | Dispatcher | view restricted record | allow | allowed | — | allow |
| C2 | Dispatcher | view restricted record | allow | allowed | — | allow |
| C1 | Dispatcher | seal court case | deny | not allowed | — | deny |
| C2 | Dispatcher | seal court case | deny | not allowed | — | deny |
| C1 | Dispatcher | post journal | deny | not allowed | — | deny |
| C2 | Dispatcher | post journal | deny | not allowed | — | deny |
| C1 | Police records clerk | enter police report | allow | allowed | — | allow |
| C2 | Police records clerk | enter police report | allow | allowed | — | allow |
| C1 | Police records clerk | seal court case | deny | not allowed | — | deny |
| C2 | Police records clerk | seal court case | deny | not allowed | — | deny |
| C1 | Police records clerk | export restricted data | deny | not allowed | — | deny |
| C2 | Police records clerk | export restricted data | deny | not allowed | — | deny |
| C1 | Police records clerk | dispose record | deny | not allowed | — | deny |
| C2 | Police records clerk | dispose record | deny | not allowed | — | deny |
| C1 | Probation officer | manage probation case | allow | allowed | — | allow |
| C2 | Probation officer | manage probation case | allow | allowed | — | allow |
| C1 | Probation officer | authorize warrant | deny | not allowed | — | deny |
| C2 | Probation officer | authorize warrant | deny | not allowed | — | deny |
| C1 | Probation officer | view restricted record | allow | allowed | — | allow |
| C2 | Probation officer | view restricted record | allow | allowed | — | allow |
| C1 | Payroll administrator | approve payroll | allow with approval by finance officer | not allowed | PPL-C1-FINANCE | allow only with approval |
| C2 | Payroll administrator | approve payroll | allow with approval by finance officer | not allowed | PPL-C2-FINANCE | allow only with approval |
| C1 | Payroll administrator | export restricted data | allow with approval by finance officer | not allowed | PPL-C1-FINANCE | allow only with approval |
| C2 | Payroll administrator | export restricted data | allow with approval by finance officer | not allowed | PPL-C2-FINANCE | allow only with approval |
| C1 | Payroll administrator | change roles | deny | not allowed | — | deny |
| C2 | Payroll administrator | change roles | deny | not allowed | — | deny |
| C1 | Risk manager | manage liability claim | allow | allowed | — | allow |
| C2 | Risk manager | manage liability claim | allow | allowed | — | allow |
| C1 | Risk manager | approve payment | deny | not allowed | — | deny |
| C2 | Risk manager | approve payment | deny | not allowed | — | deny |
| C1 | Risk manager | approve contract | deny | not allowed | — | deny |
| C2 | Risk manager | approve contract | deny | not allowed | — | deny |
| C1 | Risk manager | view restricted record | allow | allowed | — | allow |
| C2 | Risk manager | view restricted record | allow | allowed | — | allow |
| C1 | Pension administrator | manage pension member | allow | allowed | — | allow |
| C2 | Pension administrator | manage pension member | allow | allowed | — | allow |
| C1 | Pension administrator | post journal | deny | not allowed | — | deny |
| C2 | Pension administrator | post journal | deny | not allowed | — | deny |
| C1 | Pension administrator | approve payment | deny | not allowed | — | deny |
| C2 | Pension administrator | approve payment | deny | not allowed | — | deny |
| C1 | Housing specialist | manage housing voucher | allow | allowed | — | allow |
| C2 | Housing specialist | manage housing voucher | allow | allowed | — | allow |
| C1 | Housing specialist | approve payment | allow with approval by finance officer | not allowed | PPL-C1-FINANCE | allow only with approval |
| C2 | Housing specialist | approve payment | allow with approval by finance officer | not allowed | PPL-C2-FINANCE | allow only with approval |
| C1 | Housing specialist | export restricted data | deny | not allowed | — | deny |
| C2 | Housing specialist | export restricted data | deny | not allowed | — | deny |
| C1 | Fleet manager | manage fleet asset | allow | allowed | — | allow |
| C2 | Fleet manager | manage fleet asset | allow | allowed | — | allow |
| C1 | Fleet manager | approve payment | deny | not allowed | — | deny |
| C2 | Fleet manager | approve payment | deny | not allowed | — | deny |
| C1 | Fleet manager | dispose record | deny | not allowed | — | deny |
| C2 | Fleet manager | dispose record | deny | not allowed | — | deny |

## City-specific notes

- **C2 Council**: City 2's governing body is the Board of Trustees; the 'Council' role is held by the Mayor of the Board.
- **C2 Court**: City 2's Court role is a liaison to Pine County Court. The decision is as the matrix states; the case, sealing and warrant are the county court's and use the county judge.
- **C2 Dispatcher**: City 2 dispatch is Pine County's; the dispatcher is a county partner account.
- **C2 Police records clerk**: City 2 public safety is the Pine County Sheriff's; the clerk is a county partner account.
- **C2 Probation officer**: City 2 probation is Pine County's; the officer is a county partner account. The town holds no probation records.
- **C2 Utility operator**: City 2 has no town utility; the operator handles district pass-through billing only. Shutoff is the district's action.
- **C2 Librarian**: City 2's library is delivered under the Pine County Library District contract.
- **C2 Inspector**: City 2 building inspection is contracted to Pine County.
- **C2 Pension administrator**: City 2's pension role is an FPPA liaison; the pension module is optional (D24).
