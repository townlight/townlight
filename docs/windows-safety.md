# Townlight Safety D20 workflow

Townlight Safety is an unpublished candidate in the `inspections-preview` build. It is not in Townlight for Windows 1.13.0.2, it has no standalone release, and its installed acceptance is pending. Do not describe it as released or city-ready.

The module package is `civicsafety` 0.1.1 on Townlight Core 1.3.0.dev4. The Windows host pins `townlight/safety` at `33699dd111226cea12127f6653a3516312da0e14`.

## Scope

The D20 slice covers three kinds of staff workpaper:

- **Public information**: a topic and plain facts, with internal notes kept as staff workpapers.
- **Training records**: a staff identifier, training topics and review flags, excluding criminal justice information (CJI).
- **Aggregate statistics**: reviewed label-and-count statistics, marked aggregate-only with CJI excluded.

It is not a police records system. It does not ingest CJI, CAD/RMS data, dispatch logs or case management records, does not use Maps, and makes no live AI or LLM calls. It has no warrants, payroll or automated decisions. Use made-up data for trials.

## Roles

- **Draft and view**: `city-staff`, `police-records-clerk`, `local-admin`.
- **Approve and publish**: `police-records-clerk`, `local-admin`. A named approver must differ from the author of that revision; self-approval is always refused.
- **Audit only**: `read-only-auditor` can read the audit trail for an item and check the audit chain, and cannot list or read staff workpapers.
- The `clerk` role and unknown roles are refused for Safety. This host-side role set does not change Core's staff registry.

## Staff workflow

1. Open **Safety** in the staff desktop. Choose a kind, then save the topic and facts (public information), the staff identifier and topics (training record), or one statistic per line as `label, count` (aggregate statistics). Internal notes stay private and are never part of the public projection.
2. Edit an item with the expected revision. Earlier revisions remain in the history; editing a published item starts a new draft revision and leaves the published revision in place.
3. An approver confirms and approves the exact revision and its SHA-256 digest.
4. An approver confirms and publishes the approved revision. Publishing records an approved public snapshot inside the Safety store; it does not send anything to a portal or email.
5. An approver can retract a published revision with a reason. The public snapshot then stops being available, while the audit trail keeps the history.

The public projection leaves out internal notes and, for training records, the staff identifier. Read-only audit accounts can enter an item ID to show its audit trail and check the audit chain.

## Storage and recovery

Safety uses the same department store switch as Utilities, Library and Elections. When PostgreSQL is available and the `civicsafety` PostgreSQL store is installed, existing `safety.sqlite3` data is copied once into the city's PostgreSQL database and the SQLite file is left unchanged. When no PostgreSQL connection is configured and no PostgreSQL authority marker exists, it uses `safety.sqlite3` under `TOWNLIGHT_DATA_DIR` or the profile's `Data` folder. If the marker shows Safety records are already in PostgreSQL and the database cannot be opened, the store refuses the old file and says it is unavailable.

Safety always prohibits self-approval; it does not follow the city `TOWNLIGHT_SELF_APPROVAL` setting. If Safety says its database cannot be opened, do not enter the records elsewhere. Ask the Townlight administrator to use System Health on the city computer to read the City workflow services log, fix the problem, and restart the services.

Each accepted create, edit, approval, publication and retraction also appends one row to the Records audit log. The host audit details carry revisions and digests, not internal notes or the retraction reason; the Safety store's own audit trail records the action history.

## What is not done yet

- Installed acceptance on a signed Windows build, including backup and restore proof, is pending.
- Maps (D37), case management, CJI, CAD/RMS, dispatch and police records are out of scope and not built.
- Website or email publication of a Safety snapshot is not wired.
