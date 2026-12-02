# ADR 0002 — Townlight is a system of record

Status: Accepted
Date: 2026-12-01
Decider: Scott (project owner)

## Context

The April 2026 "Principal Engineer Charter" said Townlight was a helper that sat beside the city's vendor systems. It said Townlight would not replace the ERP, utility billing, permitting or courts, and that a worker should decline any feature that entered those markets.

That rule is withdrawn. A helper leaves the city locked in to the vendor for the work Townlight does not do, so the city still rents the software it depends on. [ADR-0001](0001-canonical-decisions-live-in-unified-spec.md) says the unified spec holds the closed decisions. The owner has now replaced the charter in full with [CHARTER.md](../../CHARTER.md), and §2 of that charter says Townlight is a system of record.

Scope is still bounded, but by a different rule. CHARTER.md §3 says Townlight builds the work a city does itself, modeled on a real full-service city. It connects to, but does not rebuild, systems the city does not own: bank settlement, county and state elections, and plant control for water and wastewater treatment. Library circulation and clinical EMS records are connected in the first release.

## Decision

Townlight is the city's system of record for the work it covers, including ERP and finance, utility billing, permitting, CAD/RMS, courts, elections administration, grants, and HR and payroll.

The old scope rule is removed from every live document. Older text that states the old rule is either corrected or marked as history. Live documents that carry the old rule and are outside this change set are listed in the change report as needing correction.

Existing ADRs keep their technical decisions. Where ADR-0005 states the old scope rule, this ADR supersedes that statement only; its connector boundary rules still stand.

## Consequences

- **Positive.** A city can leave its vendors for the whole suite, not one department at a time. This is the lock-in fix the charter exists for.
- **Positive.** The catalog "what NOT to build" sections (§16–19) now say what is in scope and how legacy data is imported, so a worker no longer reads a rule that contradicts the charter.
- **Negative.** The build surface is much larger. ERP, utility billing, permitting and courts are deep systems with money, statute and due-process risk.
- **Mitigation.** "Complete at first release" applies to the first full release, not to today's beta. `STATUS.md` stays the one source of truth for what is shipped, and CHARTER.md §4 promise 8 holds: a capability counts only after it passed on the installed product.
- **Mitigation.** Money, disclosure and access expected results are written first by someone who does not see the code (CHARTER.md §7).

## References

- [CHARTER.md](../../CHARTER.md) — §2 (what Townlight is), §3 (what Townlight builds), §8 (where the truth lives).
- [ADR-0001](0001-canonical-decisions-live-in-unified-spec.md) — decisions live in the unified spec.
- [ADR-0005](../architecture/ADR-0005-connector-import-export-boundaries.md) — connector boundaries; its scope sentence is superseded by this ADR.
