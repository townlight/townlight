# Role and permission matrix

One line for each role and action. A decision is `allow`, `deny`, or `allow with approval by` another named person. A sensitive action always has at least one deny line. The roles are every person named in section 1 of the acceptance plan, the read-only auditor from plan S1, and the eight more in section 6A.5 of the build plan.

Sensitive actions are: view restricted record, approve payment, publish election notice, dispose record, seal court case, authorize utility shutoff, change roles, open sealed bid, export restricted data, authorize warrant, post journal, and approve contract.

| Role | Action | Decision | Basis |
|---|---|---|---|
| Clerk | prepare agenda | allow | Clerk drafts the agenda under the chair's direction. |
| Clerk | record minutes | allow | Clerk records the meeting and votes. |
| Clerk | publish election notice | deny | Only the election official publishes; the clerk cannot self-publish. |
| Clerk | seal court case | deny | Sealing is a court action. |
| Clerk | view restricted record | deny | Clerk sees the public projection only. |
| Clerk | change roles | deny | Role changes do not sit with the clerk. |
| Council | adopt ordinance | allow | Council adopts by recorded vote. |
| Council | approve budget | allow | Council adopts the budget as appropriations. |
| Council | approve payment | deny | Payments post from finance, not from a council vote. |
| Council | post journal | deny | The ledger posts from finance only. |
| Council | open sealed bid | deny | Sealed bids open only at a timed procurement opening. |
| Council | approve contract | deny | Contracts are awarded through procurement. |
| Records officer | intake records request | allow | Records officer opens and tracks the request. |
| Records officer | redact record | allow | Records officer makes and checks the release copy. |
| Records officer | dispose record | allow with approval by city attorney | A legal hold check comes before any disposal. |
| Records officer | export restricted data | allow with approval by city attorney | A restricted export needs counsel sign-off. |
| Records officer | view restricted record | allow | Records officer works the restricted original. |
| Planner | review zoning application | allow | Planner reviews against effective zoning. |
| Planner | approve parcel cutover | allow with approval by planner supervisor | Cutover needs a second planner. |
| Planner | seal court case | deny | Sealing is a court action. |
| Planner | authorize warrant | deny | Warrants are a court decision. |
| Planner | dispose record | deny | Disposal stays with Records. |
| Inspector | record field inspection | allow | Inspector records field results. |
| Inspector | issue certificate | allow with approval by inspector supervisor | Issuance needs the required sign-offs. |
| Inspector | approve payment | deny | Inspector does not post money. |
| Public works crew | complete work order | allow | Crew closes the work order. |
| Public works crew | view restricted record | deny | Crew sees the public work order only. |
| Public works crew | dispose record | deny | Disposal stays with Records. |
| Public works crew | post journal | deny | Cost posts from finance. |
| Public works crew | authorize utility shutoff | deny | Shutoff needs utility approval. |
| Librarian | author scheduled publication | allow | Librarian prepares the event. |
| Librarian | publish library event | allow | Librarian publishes the approved event. |
| Librarian | approve payment | deny | Librarian does not post money. |
| Parks coordinator | manage park reservations | allow | Parks coordinator runs reservations. |
| Parks coordinator | reconcile park payment | allow with approval by finance officer | Settlement match needs finance. |
| Parks coordinator | post journal | deny | The ledger posts from finance. |
| Election official | publish election notice | allow with approval by a second election official | Independent approval is required. |
| Election official | approve election notice | allow with approval by a second election official | Self-approval is prohibited. |
| Election official | view restricted record | deny | Election official sees public election data only. |
| Election official | change roles | deny | Role changes do not sit with elections. |
| Finance officer | post journal | allow | Finance posts balanced journals. |
| Finance officer | close period | allow with approval by finance supervisor | Close needs a second finance officer. |
| Finance officer | approve payment | allow with approval by a second finance officer | Payment needs separate approval. |
| Finance officer | open sealed bid | allow with approval by city attorney | Opening is timed and witnessed. |
| Finance officer | approve contract | allow with approval by city attorney | Contract award needs counsel review. |
| Finance officer | change roles | deny | Role changes do not sit with finance. |
| Cashier | accept counter payment | allow | Cashier takes the counter receipt. |
| Cashier | approve payment | deny | Cashier does not approve its own receipt. |
| Cashier | post journal | deny | The ledger posts from finance. |
| Cashier | authorize utility shutoff | deny | Shutoff needs utility approval. |
| Cashier | open sealed bid | deny | Sealed bids open at procurement only. |
| Utility operator | record meter reading | allow | Operator records the reading. |
| Utility operator | authorize utility shutoff | allow with approval by utility supervisor | Shutoff needs supervisor approval. |
| Utility operator | post journal | deny | The ledger posts from finance. |
| Utility operator | export restricted data | deny | Operator sees the account projection only. |
| HR administrator | maintain personnel record | allow | HR keeps restricted personnel records. |
| HR administrator | approve payroll | allow with approval by payroll administrator | Payroll needs the payroll administrator. |
| HR administrator | export restricted data | deny | HR exports exclude restricted material. |
| HR administrator | change roles | deny | Role changes do not sit with HR. |
| City attorney | set legal hold | allow | Attorney sets and lifts legal holds. |
| City attorney | view privileged record | allow | Attorney sees privileged advice. |
| City attorney | seal court case | deny | Sealing is a court action. |
| City attorney | dispose record | deny | Disposal stays with Records. |
| Court | seal court case | allow with approval by judge | Judge approves sealing. |
| Court | authorize warrant | allow with approval by judge | Judge approves the warrant decision. |
| Court | view restricted record | allow | Court works the sealed case. |
| Court | post journal | deny | Finance receives approved totals and reference IDs only. |
| Court | dispose record | deny | Court records follow Records disposal. |
| Read-only auditor | view restricted record | allow | Auditor reads under the audit grant. |
| Read-only auditor | export restricted data | deny | Auditor is read-only. |
| Read-only auditor | change roles | deny | Auditor does not change roles. |
| Read-only auditor | post journal | deny | Auditor does not post. |
| Dispatcher | create call record | allow | Dispatcher opens the call record. |
| Dispatcher | assign unit | allow | Dispatcher assigns the unit. |
| Dispatcher | view restricted record | allow | Dispatcher sees dispatch records. |
| Dispatcher | seal court case | deny | Sealing is a court action. |
| Dispatcher | post journal | deny | Dispatch does not post money. |
| Police records clerk | enter police report | allow | Clerk enters the report. |
| Police records clerk | seal court case | deny | Sealing is a court action. |
| Police records clerk | export restricted data | deny | Police exports follow the disclosure policy only. |
| Police records clerk | dispose record | deny | Disposal stays with Records. |
| Probation officer | manage probation case | allow | Officer manages the case. |
| Probation officer | authorize warrant | deny | Warrants are a court decision. |
| Probation officer | view restricted record | allow | Officer sees the case. |
| Payroll administrator | approve payroll | allow with approval by finance officer | Payroll posts after finance sign-off. |
| Payroll administrator | export restricted data | allow with approval by finance officer | Export needs finance sign-off. |
| Payroll administrator | change roles | deny | Role changes do not sit with payroll. |
| Risk manager | manage liability claim | allow | Risk manager runs the claim. |
| Risk manager | approve payment | deny | Risk manager does not post money. |
| Risk manager | approve contract | deny | Contracts go through procurement. |
| Risk manager | view restricted record | allow | Risk manager sees claim records. |
| Pension administrator | manage pension member | allow | Administrator runs the plan. |
| Pension administrator | post journal | deny | The ledger posts from finance. |
| Pension administrator | approve payment | deny | Payments post from finance. |
| Housing specialist | manage housing voucher | allow | Specialist runs the voucher. |
| Housing specialist | approve payment | allow with approval by finance officer | Landlord payment needs finance. |
| Housing specialist | export restricted data | deny | Exports follow the disclosure policy. |
| Fleet manager | manage fleet asset | allow | Manager runs the fleet. |
| Fleet manager | approve payment | deny | Payments post from finance. |
| Fleet manager | dispose record | deny | Disposal stays with Records. |

## Notes

- One person may hold more than one role. Each role still carries its own deny lines.
- An approval line names the person who must approve. The approver cannot be the same person as the actor.
- Self-approval is prohibited wherever the decision says "approval by a second" person.
