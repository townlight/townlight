# Townlight for Windows 1.13.0.3 department workflows

Townlight for Windows 1.13.0.3 is a signed public beta, desktop build 1.13.0-3, with Townlight Utilities, Townlight Library, and Townlight Elections for staff-led public workflows.

[Signed Windows installer](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/Townlight-Windows-x64-1.13.0.3.msi) · [Release and checksums](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md)

## Access and setup

Named staff permissions, a configured HTTPS portal, SMTP, Records, and host services are required. Configure city-specific settings using the [shared staff guide](installer/windows-shared-staff.md) and [Portal guide](portal/guide.md). The host keeps the authoritative data and runs scheduled delivery while the staff desktop is closed.

## Utilities

An administrator registers the approved billing guidance policy and its version. A clerk opens the original 311 case, selects the cited policy, drafts the reply with protected notes, and explicitly approves the reply. The resident tracker shows the reply and citation, and the resident receives a matching email. Retry the same approved reply using its durable key. The workspace covers guidance and replies.

## Library

Staff save the program title, time, location, public description, and private notes, then a local administrator approves that version. A separate Communications review, approval, and scheduling step publishes the approved snapshot to the portal and sends it to opted-in subscribers. Link the published article revision to the program revision and verify its Records archive. Use this workflow for program announcements. If a delivery returns an uncertain result, reopen the saved article and reconcile its delivery and archive receipts before retrying it.

## Elections

A clerk drafts the checklist with jurisdiction, election, official source URL, and source version. An administrator designates an eligible official who differs from the author, who approves the exact revision. Separate Communications approval publishes it, and a correction is independently approved, uses the same URL, and retains separate immutable Records archives. Use this workflow for staff-approved checklists and corrections. If the link is missing, attach the earlier article revision before scheduling a correction. Leave the previous revision live until the correction publishes.

## Privacy and recovery

Private notes remain staff workpapers and are excluded from public, mail, and archive. An account change clears private UI and late responses. The shared host keeps Utilities, Library and Elections workpapers in the shared PostgreSQL database when it is available; it is available in the Townlight for Windows 1.13.0.3 installation. On first start, existing data in `utilities.sqlite3`, `library.sqlite3` and `elections.sqlite3` under an explicit `TOWNLIGHT_DATA_DIR` or profile/Data is copied once into PostgreSQL; the SQLite files stay unchanged. Officials config stays under profile/config. If Utilities, Library or Elections says that its database cannot be opened, do not enter the records elsewhere; ask the Townlight administrator to use System Health on the city computer to read the City workflow services log, fix the problem, and restart the services.

With existing stopped writers, back up and restore full Data plus config, preserving 311/Comms/Records data. Do not copy live partial DBs. Reopen original IDs, revisions, and receipts after restart.

For recovery, verify the same case IDs, exact article and source revisions, and Records attachments after restart or restore. Shared staff generates receipt and attachment identifiers without disclosing server storage paths.

## Installed verification

Townlight for Windows 1.13.0.3 is a feature update. It adds the Request pile and draft answers to Townlight Records on Windows: a clerk can bring in public records requests from email files, lists, or a read-only mailbox, count due dates under the Colorado and Massachusetts records laws, and draft, approve, and send answers one request at a time. It adds released-before copies, a requester's private page for requests sent from the town website, and optional local-AI help to find repeat requests (off until an administrator turns it on). Townlight Safety 0.1.1 is included as an unpublished `inspections-preview` candidate: it stores approved public information, training records, and aggregate statistics, excludes criminal-justice information, and is not police records. The city website gets fixes for Parks, 311, email preferences, meeting captions, and public records requests. Security fixes stop the Resident/Public walk-up screen from showing other people's records requests and clear staff data when switching to Resident/Public. Townlight Core is 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9, and Townlight Code 1.0.11. No module version changed from 1.13.0.2. The hosted strict checks covered Utilities, Library and Elections workflows, website publication, and backup and recovery; Utilities, Library and Elections stored their records in PostgreSQL, staff sessions were durable, and publications were signed and accepted by the portal.

Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data.

See the [public acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) for installer identity, exact hashes, and the verification boundary. The hosted check uses controlled portal and email fixtures. For a city rollout, validate the configured portal, SMTP, and local recovery process before relying on them.
