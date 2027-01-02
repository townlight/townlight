## Townlight for Windows 1.13.0.3

Townlight for Windows 1.13.0.3 is a signed public beta, desktop build 1.13.0-3 on Townlight Core 1.3.0.dev4.

Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data.

Townlight for Windows 1.13.0.3 is a feature update. It adds the Request pile and draft answers to Townlight Records on Windows: a clerk can bring in public records requests from email files, lists, or a read-only mailbox, count due dates under the Colorado and Massachusetts records laws, and draft, approve, and send answers one request at a time. It adds released-before copies, a requester's private page for requests sent from the town website, and optional local-AI help to find repeat requests (off until an administrator turns it on). Townlight Safety 0.1.1 is included as an unpublished `inspections-preview` candidate: it stores approved public information, training records, and aggregate statistics, excludes criminal-justice information, and is not police records. The city website gets fixes for Parks, 311, email preferences, meeting captions, and public records requests. Security fixes stop the Resident/Public walk-up screen from showing other people's records requests and clear staff data when switching to Resident/Public. Townlight Core is 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9, and Townlight Code 1.0.11. No module version changed from 1.13.0.2.

- **Utilities** sends a cited policy reply to the original 311 case and resident tracker.
- **Library** publishes approved program announcements through Communications and links the archived revision in Records.
- **Elections** publishes approved official checklists and same-URL corrections with retained Records versions.

The `inspections-preview` build also wires Townlight Safety 0.1.1 (`civicsafety`) as an unpublished candidate for the D20 slice: approved public information, non-sensitive training records and reviewed aggregate statistics only. It is included in Windows 1.13.0.3 (not in Windows 1.13.0.2), has no standalone release, and Safety backup and restore proof on the installed product is pending. See the [Safety D20 candidate guide](docs/windows-safety.md).

Named staff permissions, a configured HTTPS portal, SMTP, Records, and host services are required. See the [Utilities, Library, and Elections operator guide](docs/windows-utilities-library-elections.md) and the [311, Communications, and Parks operator guide](docs/windows-311-communications-parks.md).

[Signed Windows installer](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/Townlight-Windows-x64-1.13.0.3.msi) · [Release and checksums](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md)

- <a href="https://townlight.org/manuals/suite.html#townlight-suite-manual" id="toc-townlight-suite-manual">Townlight Suite Manual</a>
  - <a href="https://townlight.org/manuals/suite.html#using-this-manual" id="toc-using-this-manual">Using this manual</a>
  - <a href="https://townlight.org/manuals/suite.html#beta-identity" id="toc-beta-identity">Beta identity</a>
  - <a href="https://townlight.org/manuals/suite.html#first-run" id="toc-first-run">First run</a>
  - <a href="https://townlight.org/manuals/suite.html#daily-workflow" id="toc-daily-workflow">Daily workflow</a>
  - <a href="https://townlight.org/manuals/suite.html#connected-workflows" id="toc-connected-workflows">Connected workflows</a>
  - <a href="https://townlight.org/manuals/suite.html#architecture" id="toc-architecture">Architecture</a>
  - <a href="https://townlight.org/manuals/suite.html#existing-product-operating-guides" id="toc-existing-product-operating-guides">Existing product operating guides</a>
  - <a href="https://townlight.org/manuals/suite.html#technical-specifications" id="toc-technical-specifications">Technical specifications</a>
  - <a href="https://townlight.org/manuals/suite.html#configuration-and-administration" id="toc-configuration-and-administration">Configuration and administration</a>
  - <a href="https://townlight.org/manuals/suite.html#api-and-integration-examples" id="toc-api-and-integration-examples">API and integration examples</a>
  - <a href="https://townlight.org/manuals/suite.html#mcp-and-automation-boundary" id="toc-mcp-and-automation-boundary">MCP and automation boundary</a>
  - <a href="https://townlight.org/manuals/suite.html#agent-ready-standard-v1.0-unreleased-main" id="toc-agent-ready-standard-v1.0-unreleased-main">Agent-Ready Standard v1.0 (unreleased main)</a>
  - <a href="https://townlight.org/manuals/suite.html#security-and-permissions" id="toc-security-and-permissions">Security and permissions</a>
  - <a href="https://townlight.org/manuals/suite.html#backup-recovery-and-maintenance" id="toc-backup-recovery-and-maintenance">Backup recovery and maintenance</a>
  - <a href="https://townlight.org/manuals/suite.html#troubleshooting" id="toc-troubleshooting">Troubleshooting</a>
  - <a href="https://townlight.org/manuals/suite.html#verified-workflows-and-limits" id="toc-verified-workflows-and-limits">Verified workflows and limits</a>
  - <a href="https://townlight.org/manuals/suite.html#terms-of-service-and-license" id="toc-terms-of-service-and-license">Terms of service and license</a>
  - <a href="https://townlight.org/manuals/suite.html#glossary" id="toc-glossary">Glossary</a>
  - <a href="https://townlight.org/manuals/suite.html#alphabetical-subject-index" id="toc-alphabetical-subject-index">Alphabetical subject index</a>
  - <a href="https://townlight.org/manuals/suite.html#source-and-document-control" id="toc-source-and-document-control">Source and document control</a>
  - <a href="https://townlight.org/manuals/suite.html#station-live-and-recorded-delivery" id="toc-station-live-and-recorded-delivery">Station live and recorded delivery</a>
  - <a href="https://townlight.org/manuals/suite.html#delivery-subject-index" id="toc-delivery-subject-index">Delivery subject index</a>

# Townlight Suite Manual

## Using this manual

Townlight connects municipal workflows around retained sources, named staff and explicit human decisions. This suite manual explains setup, shared operating procedures and cross-product handoffs, including the bounded Access and Notice workflows. Set up Station during Townlight first run, or use Settings → Modules → Townlight Station on an existing installation. Standalone CivicCast remains a separate product.

Staff should start with First run and Connected workflows. Administrators should read Architecture, Configuration, Security and Recovery. Developers should use the API reference and per-product source contracts. Each acceptance result applies only to the artifact identified by its receipt.

## Beta identity

| Identity | Value |
|---|---|
| Public documentation identity | Townlight Beta 1 |
| Windows MSI version | 1.13.0.3 |
| Native desktop source version | 1.13.0-3 |
| Released artifact identity | [SHA-256 checksums](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/SHA256SUMS-Windows-1.13.0.3.txt) and [Windows acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) |
| Corresponding source | [Windows x64 beta release](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3) |
| Current owned software license | Apache-2.0 (code); CC BY 4.0 (documents) |
| Supported acceptance profile | Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data. |

Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data.

### Component versions

| Component | Distribution | Installed version |
|---|---|---|
| Core | townlight-core | 1.3.0.dev4 |
| Records | townlight-records | 1.8.3 |
| Meetings | townlight-meetings | 1.0.9 |
| Code | townlight-code | 1.0.11 |
| Zoning | townlight-zoning | 0.2.3 |
| Planning | townlight-planning | 0.4.0.dev2 |
| Permitting | townlight-permitting | 0.3.0+dev.2 |
| Inspections | townlight-inspections | 0.3.0+dev.2 |
| Station | townlight-station | 0.4.4 |
| Access | townlight-access | 0.5.0 |
| Notice | townlight-notice | 0.3.0 |
| Boards & Commissions | townlight-boards | 0.2.1 |
| Contracts | townlight-contracts | 0.2.1 |
| Procurement | townlight-procurement | 0.3.1 |
| Data | townlight-data | 0.2.0 |
| Budget | townlight-budget | 0.2.0 |
| Grants | townlight-grants | 0.3.0 |
| 311 | townlight-311 | 0.2.0 |
| Communications | townlight-comms | 0.2.1 |
| Parks | townlight-parks | 0.2.0 |
| Utilities | civicutility | 0.2.0 |
| Library | civiclibrary | 0.2.0 |
| Elections | civicelections | 0.2.0 |
| Local runtime | townlight-runtime | 0.5.0 |

Utilities, Library, Elections and Safety keep their original `civic*` distribution names (`civicutility`, `civiclibrary`, `civicelections`, `civicsafety`); in the Windows suite they are Townlight Utilities, Townlight Library, Townlight Elections and Townlight Safety. Townlight Safety 0.1.1 is an unpublished candidate in the `inspections-preview` build included in Windows 1.13.0.3 (not in Windows 1.13.0.2).

| Unpublished candidate | Distribution | Candidate version |
|---|---|---|
| Safety | civicsafety | 0.1.1 |

## First run

See the [Windows acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) for the exact installed checks and their scope.

### Fresh installation

Run the signed Windows 1.13.0.3 MSI and use an empty database and a new Townlight profile for first run.

1. Download the signed MSI, corresponding source, and checksums from the [Windows x64 beta 1.13.0.3](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3) release.
2. Verify the MSI hash and Authenticode publisher before installation. See the [Windows acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) for the tested setup.
3. Launch Townlight under the intended Windows account and choose storage folders. In setup, choose the profile labeled **Townlight Inspections candidate** (it installs all 23 modules); see [component versions](#component-versions) for their versions.
4.  Enter the city profile, time zone and contacts. Create the first named local administrator, sign in and choose protected backup storage. **Continue without local AI** is valid for the deterministic workflows.
5.  Select **Run Health Check**, then choose **Finish setup**; in System Health, if **Prepare Records** appears, choose it and follow its prompts, otherwise skip it.
6.  Create named staff through Settings. Import authorized sources using each product’s source library. All examples in this package are synthetic; they are not municipal authority.
7.  Set up Station during first run with the profile labeled Townlight Inspections candidate or with Meetings and Records selected. On an existing installation, open Settings → Modules → Townlight Station → Set up meeting recording. Configure vision explicitly only if automatic photo drafting is selected.

Station needs a fast PC: it records 1080p at 30 frames per second on the processor only (no graphics-card encoder). Make a test recording of a few minutes before relying on it.

### Existing installation

**Evaluating an upgrade.** For an existing city, make and verify a backup before testing an upgrade. Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data. Use an isolated copy for evaluation.

## Daily workflow

[Windows staff workflow guide](https://townlight.org/manuals/windows-staff-workflows.html) covers Boards & Commissions, Contracts, Procurement, staff roles and linked records.

Sign in with your own named account. Confirm the selected workspace, open a saved record and check its source/version before editing. Save the work, record the intended review and inspect its audience. Use an explicit export or cross-product selection when a copy is required. Sign out when finished. Use the product manual for its field-level procedure.

Use your own named account and save before leaving a screen. A saved draft is durable; unsaved form text may not be. If a write has an unknown result, reopen its record before repeating it.

Read source jurisdiction, dates, citation, version and visibility. A copied source hash identifies exact bytes, not their legal applicability. If a source changes or permission is removed, resolve the source problem rather than substituting stale cached content.

Keep originals and derivatives separate. Review the intended audience before export. A public summary excludes private fields only through the applicable copy contract and your review. A renamed private packet is still private content.

Drafting, review, approval, attachment, export, fulfillment and publication are separate operations. A Townlight workpaper does not itself adopt law, issue a permit, impose a fine or release a records response. The responsible staff member records the applicable decision.

### Request pile (Windows 1.13.0.3)

In Windows 1.13.0.3, desktop build 1.13.0-3. Not in Windows 1.13.0.2. No real Microsoft 365 or Google mailbox has been tried for mailbox sign-in yet.

Townlight Records adds a **Request pile** tab. It puts many records requests in one list, counts due dates, and suggests repeats and marks for a person to decide. It uses no AI unless an administrator turns on the local AI that finds more repeats. Read the [request pile guide](docs/windows-records-request-pile.md) for the buttons, due dates, and limits.

After you restore an older backup, check the private pages of website requests before using them again. Townlight does not turn the connection to the town website off by itself, so an answer or file that was taken back after the backup can return on a private page until the city PC sends a fresh records state, and a private link made after the backup stops opening. An old private link that was replaced after the backup stays closed. Read each private page, take back anything that came back, and make a new private link for each request whose link stopped opening. Ask city IT to run `python manage.py requeue_records_requests --since <day>` on the town website server and wait for the next records state. The [request pile guide](docs/windows-records-request-pile.md) has the details.

## Connected workflows

### Utilities replies to the original 311 case

An administrator registers the approved billing guidance policy and its version. A clerk opens the original 311 case, selects the cited policy, drafts the reply with protected notes, and explicitly approves the reply. The resident tracker shows the reply and citation, and the resident receives a matching email. Retry the same approved reply using its durable key. The workspace covers guidance and replies.

### Library programs to Communications and Records

Staff save the program title, time, location, public description, and private notes, then a local administrator approves that version. A separate Communications review, approval, and scheduling step publishes the approved snapshot to the portal and sends it to opted-in subscribers. Link the published article revision to the program revision and verify its Records archive. Use this workflow for program announcements.

### Elections checklists and corrections

A clerk drafts the checklist with jurisdiction, election, official source URL, and source version. An administrator designates an eligible official who differs from the author, who approves the exact revision. Separate Communications approval publishes it, and a correction is independently approved, uses the same URL, and retains separate immutable Records archives. Use this workflow for staff-approved checklists and corrections.

Named staff permissions, a configured HTTPS portal, SMTP, Records, and host services are required. Follow the [department workflow guide](docs/windows-utilities-library-elections.md) for approval roles, retried delivery, links, and recovery.

### Safety D20 candidate

Staff save approved public information, non-sensitive training records or reviewed aggregate statistics, with internal notes kept out of the public projection. A named approver who differs from the author approves the exact revision, optionally publishes it, and can retract it with a reason; read-only auditors see the audit trail and can check its chain. Townlight Safety is not a police records system: it excludes CJI, CAD/RMS, dispatch, case management and Maps, and makes no live AI calls. It is an unpublished candidate in the `inspections-preview` build included in Windows 1.13.0.3 (not in Windows 1.13.0.2); Safety backup and restore proof on the installed product is pending. Follow the [Safety D20 candidate guide](docs/windows-safety.md) for roles, storage and limits.


### Meeting capture to a Records response

1.  Meetings staff create the meeting and assign agenda items; save the canonical records.
2.  An authorized Station operator opens a one-use staff launch, chooses that meeting and a configured live input or managed file, then starts capture.
3.  Stop and wait for completed validated media. Inspect the content and provenance. Partial/failed attempts stay separate.
4.  Records-authorized staff explicitly attach the completed recording to an existing request. The receiver verifies bytes/hash and retains one locked private original, including on an identical retry.
5.  Records separately prepares any release copy, records release/redact/exempt decisions, approves exact response text, exports the response/package and fulfills the request. Capture and handoff do not publish it.

### Download a private Records attachment

Authorized Records staff signed into the shared Windows workstation should open Records Requests and an existing saved request. Beside the private managed document, choose **Download private attachment**, then choose a new destination file or cancel. Townlight compares the byte count and SHA-256 before saving and reports the destination, count, and hash; protect the workstation copy as private Records evidence, with review and publication kept separate.

### Legislation to cited staff guidance

Code imports a retained source and creates a proposal connection to actual Meetings evidence. Authorized staff record adoption, then a separate codification decision. Zoning uses the cited Code context with imported parcels and rules. Permitting and Inspections select permitted cited authority for reviewed workpapers. An import, draft or meeting motion does not replace the actual adoption/codification decisions.

### Policy and land-use evidence to Records

Planning imports adopted policy revisions, including neighborhood applicability, and selects permitted Meetings/Zoning evidence. Staff save and review the exact analysis, then create the audience-specific snapshot. Planning initiatives/amendments retain their own history. Permitting and Inspections independently review their saved cases and prepare separate Records copies. Records rechecks the source/version/hash and owns the response release. Private notes and contact/property details must not be copied by relabeling a staff packet.

### Shared foundation and recovery

Core provides shared contracts, named account/session support, ingestion/task helpers and coherent recovery. Supporting Notice and Access are included where selected. These relationships do not establish all 56 directed product pairs, universal vendor integration or unrestricted federation.

### Shared Windows staff and approved portal publication

Shared Windows staff access and approved portal publication were introduced in 1.9.2.1 and remain available in 1.13.0.3; earlier test scope is version-specific. In shared mode, named Windows workstations use Meetings and Records through the city's private HTTPS endpoint, while the host owns the database, managed files and Station capture. Townlight Clerk and Records Staff remain separate named roles; existing City Staff and Local Admin retain only the actions their previous permissions allow, and Code Staff gains no Meetings or Records authority. On a workstation, clerks can prepare council packets and send a reviewed correction; the host verifies copied files and records the operator. Station capture and administration remain on the host.

Fulfilling a Records request does not publish its contents. Staff must separately review and approve the exact council packet revision or eligible Records release copy for the portal. The shared host queues approved actions, retries after sign-out, outage or restart, and reports the confirmed status in Meetings. A packet correction replaces that packet only; packet and recording withdrawals are separate. Read the [Windows staff workflow guide](https://townlight.org/manuals/windows-staff-workflows.html), [shared staff guide](docs/installer/windows-shared-staff.md), and [Portal guide](https://github.com/townlight/townlight/blob/main/docs/portal/guide.md). The historical Windows 1.9.2.1 acceptance used synthetic data and a test portal on the physical host with a clean Windows Sandbox guest on the same PC; it does not establish recovery under another Windows account, or a production portal or city network.

### Product guide directory

| Product | Purpose | Manual |
|----|----|----|
| Core | A shared foundation for accountable municipal work. | [Core](https://townlight.org/manuals/core.html) |
| Records | From request intake to a deliberate release. | [Records](https://townlight.org/manuals/records.html) |
| Meetings | Keep the agenda, decisions and evidence connected. | [Meetings](https://townlight.org/manuals/meetings.html) |
| Code | Trace every section to its source and history. | [Code](https://townlight.org/manuals/code.html) |
| Zoning | Bring parcel context and cited rules into one review. | [Zoning](https://townlight.org/manuals/zoning.html) |
| Planning | Connect policy, analysis and municipal progress. | [Planning](https://townlight.org/manuals/planning.html) |
| Permitting | Prepare a complete, cited intake for staff review. | [Permitting](https://townlight.org/manuals/permitting.html) |
| Inspections | Preserve evidence and review every draft finding. | [Inspections](https://townlight.org/manuals/inspections.html) |
| Station | Capture the meeting and preserve its evidence. | [Station](https://townlight.org/manuals/station.html) |

## Architecture

<img src="https://townlight.org/assets/suite-architecture.svg" class="flow" alt="Townlight Suite architecture and evidence flow" />

The drawing shows the principal staff/evidence path. Native commands carry trusted identity to Python business services; PostgreSQL and retained original files hold durable state. A downstream copy does not silently transfer decision authority. Station has its own configured authority/media boundary, database and mutable files. The connected-workflow text supplies the drawing’s reading order and accessibility alternative.

## Existing product operating guides

Use each product’s operating chapter for its actual controls, inputs, readback and refusal states. The suite coordinates evidence and authority; it does not replace those product decisions. Station requires an explicitly configured paired runtime and its separate operating procedure. The Code importer submits directly; Planning’s source library has its own preview/confirmation flow.

- [Core operating procedure](https://townlight.org/manuals/core.html#shared-catalog-rules-and-scaffolding).
- [Records operating procedure](https://townlight.org/manuals/records.html#fees-messages-notifications-and-local-intake).
- [Meetings operating procedure](https://townlight.org/manuals/meetings.html#transcript-corrections-and-action-items).
- [Code operating procedure](https://townlight.org/manuals/code.html#cited-questions-summaries-and-local-synchronization).
- [Zoning operating procedure](https://townlight.org/manuals/zoning.html#discretionary-processes-and-staff-review).
- [Planning operating procedure](https://townlight.org/manuals/planning.html#exploration-initiatives-and-amendments).
- [Permitting operating procedure](https://townlight.org/manuals/permitting.html#describe-a-project-and-read-source-grounded-guidance).
- [Inspections operating procedure](https://townlight.org/manuals/inspections.html#evidence-limits-outlines-and-previous-cases).
- [Station operating procedure](https://townlight.org/manuals/station.html#scheduling-playout-and-recovery).

## Technical specifications

### Runtime and storage

The 1.9.1.1 camera and microphone test remains evidence for that historical release. Windows 1.9.2.1 acceptance covers the shared staff workflows and same-machine cold recovery listed in its release summary. Its native shell uses **Rust 2021, Tauri 2 and Microsoft WebView2**; browser assets are JavaScript built with **Vite 8.4.2**. This describes the native desktop frontend; Station has a separate React operator, specified below or in its product manual. Canonical business workflows use bundled **CPython 3.13.5, FastAPI, Pydantic, SQLAlchemy and Alembic**, with **PostgreSQL 17 / PostGIS** and managed original files. Bundled dependency versions are recorded with the release evidence. Package minimum Python requirements can differ from the bundled executable; the metadata reference preserves both. No stack rewrite is implied by the beta label.

The native transport is fixed to loopback `127.0.0.1:15480`; PostgreSQL uses the configured local runtime port (default `15432`). Optional local model service defaults to `127.0.0.1:15434`. Those are deployment defaults, not internet endpoints. The runtime has health, module and readiness endpoints; readiness is stronger than process existence. The task queue is the existing local Core task infrastructure, not an assertion that a separate Redis service is required for this desktop composition.

The default native profile is `%LOCALAPPDATA%\CivicSuite`; the historical directory name remains part of compatibility. Do not rename it to Townlight. A configured `TOWNLIGHT_PROFILE_ROOT` must be absolute. Local configuration and secrets live under that profile; protected managed files and database state must be backed up coherently. Source/runtime identity is distinct from a product’s display label.

### Data and consistency

Each product retains the records described in its manual. The common desktop uses one canonical PostgreSQL-backed domain with product-owned tables/schemas and managed file storage. Station has a separate database and media store.

Versioned saves use expected prior revision identifiers where defined. Reopen and reconcile on conflict. Exact exports and handoffs use source IDs, current visibility, revision and SHA256. Review belongs to the saved revision and does not transfer silently to edited text. Database changes use the owning product’s migrations; a request or readiness check is not an authorization to mutate schema.

### Capacity and platform statements

This beta has synthetic single-profile workflow evidence. It does not have a published benchmark for concurrent staff capacity, minimum RAM/CPU, large-source limits or a field SLA. Do not turn a developer machine’s specification into a supported minimum. The release download lists the exact MSI size; allow additional disk for extracted runtime, database, originals, exports, media and backups. Select equipment/storage after sizing those actual workloads.

The exact [runtime payload lock](https://townlight.org/reference/runtime-payload-lock.json) records pinned files, sizes and hashes. The [component metadata](https://townlight.org/reference/component-metadata.json) records shipped dependency declarations. These references are more precise than a manually copied dependency list. Third-party and historical license notices must accompany their matching payloads.

### Station operator and media components

The native desktop frontend above is distinct from Station’s browser operator. The pinned operator package `townlight-station-operator` is version **0.1.0**, using **React/react-dom 19.1.1**, **TypeScript 5.9.2**, **Vite 7.3.7** and the React Vite plugin 5.0.2. Station serves its built assets through its own operator API. Its Python control/API package is **townlight-station 0.4.4**, while its retained storage identity remains **0.1.0**. These identities have different purposes and are not renumbered.

The separate pinned CivicCast-derived media engine (CivicCast is a separate meeting-broadcast product) uses Python/native GStreamer processing and bounded media children. It is not the standalone CivicCast application. Station’s control database, data root, service/configuration and update identity remain independent. This describes the current mixed stack; no runtime rewrite or CivicCast migration is implied.

## Configuration and administration

### Native deployment configuration

Use Setup, Settings and System Health for supported staff operation. Administrators provision folders, backup storage, named accounts and the city profile. Select the profile labeled **Townlight Inspections candidate** (it installs all 23 modules) for the bounded desktop composition, including Access, Notice, Boards & Commissions, Contracts, and Procurement. Station remains a separate service boundary. Do not use a standalone product’s demo server as a substitute for the installed workspace.

Technical deployments use `TOWNLIGHT_PRODUCT_PROFILE`, `TOWNLIGHT_PROFILE_ROOT`, `DATABASE_URL`, `TOWNLIGHT_RUNTIME_PORT`, `PORTAL_MODE` and the runtime-managed secret files. Treat database URLs and native session proofs as secrets. The installed native domain runtime explicitly refuses non-loopback binding. `PORTAL_MODE=private` is the accepted posture; changing it does not by itself commission an internet portal, authentication provider or reverse proxy.

The isolated documentation exporter sets a fictional profile and unusable synthetic database origin only to read schemas; those values are not deployment configuration. Keep deployment values in the intended process/account scope. An already-running process does not automatically inherit later environment edits.

## API and integration examples

### Native command example

The following JavaScript belongs in the existing trusted Townlight frontend/development environment with `invoke` imported from `@tauri-apps/api/core`. It is not a command for an arbitrary web page or an instruction for nontechnical staff. IDs must come from records created in an isolated synthetic exercise.

``` javascript
import { invoke } from '@tauri-apps/api/core';
const result = await invoke('meetings_domain_request', {request: {operation: 'get-proceedings', id: meetingId}});
console.log(result);
```

### Trusted local HTTP example

A script on the Townlight computer can use an **agent key**. An administrator makes the key in **Settings**, **Agent Access**. Agent Access is on `main` for the next Windows release and is not in Windows 1.13.0.3. Use a practice city, not real city data. The key must permit **Look** for Meetings. The [Agent Access guide](docs/windows-agent-access.md) gives the full list of tools.

``` powershell
$key = Read-Host 'Agent key' -MaskInput
$call = @{ jsonrpc = '2.0'; id = 1; method = 'tools/call'; params = @{ name = 'meetings_search'; arguments = @{} } }
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:15480/api/v1/agent/mcp' `
  -Headers @{ Authorization = "Bearer $key" } -ContentType 'application/json' -Body ($call | ConvertTo-Json -Depth 6)
Remove-Variable key
```

### A synthetic write with subsequent readback

This example saves one made-up meeting and reads it back. The key must permit **Look and save drafts** for Meetings. If the write gives no answer, look at the saved meetings before you try again. A person must check the meeting. The script cannot publish it.

``` powershell
$key = Read-Host 'Agent key' -MaskInput
function Invoke-Townlight($tool) {
  $call = @{ jsonrpc = '2.0'; id = 1; method = 'tools/call'; params = $tool }
  $answer = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:15480/api/v1/agent/mcp' `
    -Headers @{ Authorization = "Bearer $key" } -ContentType 'application/json' -Body ($call | ConvertTo-Json -Depth 6)
  if ($answer.result.isError) { throw $answer.result.content[0].text }
  $answer.result.content[0].text | ConvertFrom-Json
}
$meeting = Invoke-Townlight @{ name = 'meetings_create_meeting'; arguments = @{
  title = 'Synthetic documentation exercise'; scheduled_start = '2027-11-05T18:00:00-07:00'
  location = 'Synthetic room'; meeting_type = 'regular' } }
Invoke-Townlight @{ name = 'meetings_get'; arguments = @{ meeting_id = $meeting.id } }
Remove-Variable key
```

`-MaskInput` needs PowerShell 7.1 or later.

### Complete technical contract

The [Suite API catalogue](https://townlight.org/api/suite.html) and [Suite API JSON](https://townlight.org/api/suite-openapi.json) describe the historical Windows 1.8.2.1 schema. For the current department workflows, use the [Windows 1.13.0.3 operator guide](docs/windows-utilities-library-elections.md), the [Safety D20 candidate guide](docs/windows-safety.md), the [shared staff guide](docs/installer/windows-shared-staff.md), and the [reference directory](https://townlight.org/reference/index.html). Station has a separate service API documented in its [product manual](https://townlight.org/manuals/station.html).

## MCP and automation boundary

Windows 1.13.0.3 has no agent endpoint. The next Windows release adds **Agent Access**: one MCP endpoint at `POST /api/v1/agent/mcp` on the Townlight computer, with tools for all 22 department parts. It is off until an administrator turns it on and makes a key in **Settings**. An agent can look and save drafts. People approve, release, publish, send, pay and delete. See the [Agent Access guide](docs/windows-agent-access.md). The suite has no `townlight mcp` command.

Other ways to connect are the documented HTTP APIs, source bundle imports, exact exports and the Station CLI. On `main`, each separate module service has its own agent endpoint too; see [docs/AGENT-API.md](docs/AGENT-API.md).

The bundled transcription code includes a **optional transcription adapter** as a separate source capability. It offers job-based `transcribe_media`, `get_transcript`, `list_jobs`, `get_job_status` and `export_transcript`, and additional tools declared in that adapter. It uses stdio first and optional Streamable HTTP, with the MCP SDK as an optional extra. It is not automatically launched, authenticated as Townlight staff or accepted as a Townlight product MCP deployment. This documentation does not add such a service.

For a transcription client already provisioned separately, an illustrative tool call is:

``` json
{"name":"get_job_status","arguments":{"job_id":"synthetic-existing-job-id"}}
```

Use a job ID returned by that transcription service. This example does not create a Townlight record or bypass its review/Records handoff. The exact optional adapter tool signatures are supplied in the [MCP source reference](https://townlight.org/reference/mcp.html). This optional transcription adapter does not turn Station meeting capture into live speech recognition.

## Agent-Ready Standard v1.0 (unreleased main)

### What this means for staff and residents

Townlight follows the [ForkCommons Agent-Ready Standard v1.0](https://github.com/forkcommons/.github/blob/main/docs/AGENT-READY-STANDARD.md). The signed Windows 1.13.0.3 installer ships Townlight Core 1.3.0.dev4, which provides Level 1 (the install manifest and documentation) only. It does not turn on any agent endpoint or change how staff sign in. The next Windows release adds **Agent Access**: one MCP endpoint at `POST /api/v1/agent/mcp` on the Townlight computer, with tools for all 22 department parts. It is off until an administrator turns it on and makes a key in **Settings**. An agent can look and save drafts. People approve, release, publish, send, pay and delete. See the [Agent Access guide](docs/windows-agent-access.md). On unreleased `main`, each separate module service adds the Level 3 discovery and operator-controlled delegated-agent surface described below. Staff decisions, approvals, releases and publication remain human actions; a delegated agent token is refused on those routes.

### Technical contract

On unreleased `main` (Townlight Core 1.3.0.dev6), each running module service mounts the shared `townlight_core.agent_ready` helpers and publishes:

- `GET /health` — JSON liveness probe (exempt from the public-agents OFF switch and public rate limit).
- `GET /robots.txt` — crawler rules with `Content-Signal: search=yes, ai-input=yes, ai-train=no` and `Allow` before `Disallow`.
- `GET /llms.txt` — plain-Markdown overview of public routes, operator controls and human-only gates.
- `GET /api/v1/public/openapi.json` — filtered public OpenAPI 3.1 schema with security schemes and private prefixes removed.
- Operator controls: `GET/PUT /api/v1/agent/policy`, `GET/POST /api/v1/agent/tokens`, `DELETE /api/v1/agent/tokens/{token_id}`, `GET /api/v1/agent/audit` — human operator session only (staff-key contract per module).
- `POST /api/v1/agent/mcp` — JSON-RPC 2.0 MCP endpoint authenticated with scoped `tl_agent_<id>.<secret>` Bearer tokens; delegated access is off by default and must be enabled by an operator.

Default operator policy: public live-agent read access (`ai-input`) is on; AI model training crawlers (`ai-train`) are off; delegated operator agents are off; the public rate limit defaults to 60 requests per minute per client. Turning public agent access off returns `403 public_agents_disabled` on shared public routes until it is turned back on; exceeding the rate limit returns `429 public_rate_limited` with `Retry-After`.

The Windows app has one agent endpoint for all the parts inside it. This repository also publishes the suite-level [install-manifest.json](install-manifest.json), [docs/AGENT-API.md](docs/AGENT-API.md) and static [docs/llms.txt](docs/llms.txt); each module repository publishes its own manifest, API guide and live discovery endpoints. The public website publishes suite-level [robots.txt](https://townlight.org/robots.txt), [llms.txt](https://townlight.org/llms.txt) and the [Agent-Ready overview](https://townlight.org/agent-ready.html).

### Architecture

```mermaid
flowchart LR
    Client[Public visitor or delegated agent] --> Discovery[Per-module /robots.txt, /llms.txt, /api/v1/public/openapi.json]
    Client --> Public[Per-module public read routes]
    Client -->|Scoped Bearer token, operator opt-in| MCP[POST /api/v1/agent/mcp]
    Operator[Human operator with staff key] --> Controls[Per-module /api/v1/agent/policy, tokens, audit]
    Discovery --> Policy[Shared public policy and rate limit]
    Public --> Policy
    MCP --> Audit[Persisted agent audit log]
    Policy --> Services[Module domain services]
    MCP --> Services
    Services --> Human[Human-only staff, approval and publication gates]
```

The diagram shows the shared boundary: discovery and public reads pass through the operator policy and rate limit; delegated MCP calls require an operator-enabled scoped token and are recorded in the audit log; staff, approval and publication routes stay behind human-only gates. See [docs/AGENT-API.md](docs/AGENT-API.md) for the full route and environment-variable reference.

## Security and permissions

Use your own named account and save before leaving a screen. A saved draft is durable; unsaved form text may not be. If a write has an unknown result, reopen its record before repeating it.

Read source jurisdiction, dates, citation, version and visibility. A copied source hash identifies exact bytes, not their legal applicability. If a source changes or permission is removed, resolve the source problem rather than substituting stale cached content.

Keep originals and derivatives separate. Review the intended audience before export. A public summary excludes private fields only through the applicable copy contract and your review. A renamed private packet is still private content.

Drafting, review, approval, attachment, export, fulfillment and publication are separate operations. A Townlight workpaper does not itself adopt law, issue a permit, impose a fine or release a records response. The responsible staff member records the applicable decision.

The native session is validated and mapped to a persisted SQL identity. An editable actor/reviewer label is not authentication. Product/module permissions and source visibility apply at the server boundary. Revoked/unavailable authority fails closed for new Station operations; a previous permission result is not a perpetual authorization.

Use protected local folders, account permissions and credential storage. Never include the native session file, database passwords, provider keys or unredacted support bundles in a public issue or generated public documentation. A local public view is not automatically a secured internet deployment. Keep network exposure and real equipment acceptance specific to the chosen beta site.

## Backup recovery and maintenance

Save work and use Core’s canonical **Backup Now** before maintenance. That operation stops writers. Preserve the coherent profile/database/document backup and its receipt, then use **Start** to resume. A source export is not a full backup.

The next Windows release adds these protections:

- **Update:** before an update changes the city data, Townlight makes one backup by itself. If the backup fails, Townlight does not change the data and tells you why.
- **Close:** if you close the window while work runs, the window stays open. It closes, and the local services stop, when the work is done.
- **Restore:** after a restore, the connection to the town website stays off. A backup does not know what staff took back after it was made. Check the website, then turn the connection on again in Records, **Settings**, **Town website**.

Use **Restore Latest Backup** through the supported controls. If the result says **Restore needs service start**, use **Start**, then **Check**, and reopen a known record. Do not repeat restore merely because services need to start. The [Windows 1.6.0.1 Beta 1 fresh-install acceptance](https://github.com/townlight/townlight/releases/tag/townlight-beta-1) verified that a fulfilled request survived restore and a post-backup marker did not.

After a restore, the previous Data and config folders are kept beside the profile as `.townlight-restore-old-...` folders, and the result names the pending cleanup path. Townlight does not remove those folders by itself. Once the restore is confirmed, an administrator may remove them, because they hold a copy of the data from before the restore.

Keep Station’s dedicated database and media evidence together in its own backup. Core’s native-profile backup must not be assumed to include an external Station data directory. Stop writers during a coordinated backup. Preserve failed media attempts and logs.

On failure, record the time, selected composition, component/installer versions and exact message. Check System Health for stopped, starting, ready or failed dependencies. Use the existing Retry control after readiness; do not create duplicate business records to refresh a stale view. Share only a redacted diagnostic bundle. Preserve secrets, original evidence, recovery material and unrelated installations.

## Troubleshooting

| Symptom | Likely meaning | Next action |
|----|----|----|
| Workspace absent | Wrong product composition or unavailable canonical runtime. | Check the selected composition. Use **Prepare Records** in System Health if the workspace still uses legacy data. Wait for readiness. |
| Cannot sign in / 401 | Missing or expired named account session. | Sign in normally; reopen a Station launch ticket if applicable. |
| Permission denied / 403 | Account, module, source or browser-origin permission. | Ask the authorized administrator to inspect the intended permission; do not invent role headers. |
| Save conflict / 409 | The saved revision, expected source hash or lifecycle changed. | Keep edits, reopen current state and reconcile deliberately. |
| Invalid input / 422 | Required field, format, geometry, source envelope or state is invalid. | Read the field detail and correct the input/source; preserve originals. |
| Service unavailable / 503 | Database, schema, connected source or configuration unavailable. | Inspect System Health and the named dependency. Preserve work; retry only after readiness. |
| Export refused | Missing exact review, approval, audience or source authorization. | Read the refusal and complete the owning product’s explicit decision. |
| Restore needs service start | The snapshot was restored but services have not resumed. | Use Start, then Check and verify a saved record; do not blindly repeat restore. |

## Verified workflows and limits

Windows 1.9.2.1 retained the bundled Station setup and ten-second camera and microphone preview before meeting recording.

See the Windows 1.9.2.1 release acceptance for the exact installed checks, artifact identity and limits.

[Release and downloads](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.2.1) · [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/ACCEPTANCE-Windows-1.9.2.1.md).

### Historical shared meeting imports · Windows 1.8.1.1

Shared meeting imports were introduced in 1.8.1.1 and remain available in 1.13.0.3; earlier test scope is version-specific.

Windows 1.8.1.1 added shared meeting imports for 31 source families, with 34 supported source/format pairs. Installed Windows Sandbox checks exercised preview, save and durable readback using public captures and fixtures, plus the documented Townlight handoffs. These checks do not establish automatic discovery on every live portal or a complete retest of every module.

[All 31 sources, formats and handoffs](https://townlight.org/manuals/meeting-imports.html) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.1.1/ACCEPTANCE-Windows-1.8.1.1.md).

See the Windows 1.9.2.1 release acceptance for the exact installed checks, artifact identity and limits.

Earlier installed workflow evidence used Records 1.8.0.dev2; the previous MSI included Records 1.8.0.dev4. The release acceptance summary and corresponding-source archive identify the exact packaged component sources, artifact hashes and installed evidence for Windows 1.9.2.1.


> **Windows 1.9.2.1 acceptance.** See the Windows 1.9.2.1 release acceptance for the exact installed checks, artifact identity and limits. [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/ACCEPTANCE-Windows-1.9.2.1.md).

> Boards & Commissions, Contracts and Procurement were added in Windows 1.8.0.1. Its [acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.0.1/ACCEPTANCE-Windows-1.8.0.1.md) identifies the staff workflows, role boundaries, persistence and upgrade exercised on that build. Those results are not a new 1.8.1.1 upgrade test.

### Windows 1.9.3.1 previous release

Windows 1.9.3.1 introduced Data reviewed Contract datasets, Budget adoption, Grants award/report and archive workflows.

[Release and downloads](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.3.1) · [Signed Windows MSI](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/Townlight-Windows-x64-1.9.3.1.msi) · [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/ACCEPTANCE-Windows-1.9.3.1.md) · [Maintainer handoff](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.3.1/HANDOFF-Windows-1.9.3.1.md)

### Historical Windows 1.9.2.1 shared staff release

Windows 1.9.2.1 added shared Meetings and Records use from a Windows workstation through the city host, reviewed council packet revisions, and queued delivery of separately approved packets and recording copies to the separately deployed portal.

Acceptance used synthetic data and a test portal on the physical Windows host with a clean Windows Sandbox guest on the same PC. It does not establish recovery under another Windows account, on a production portal or in city network operation, direct MSI upgrade from an earlier version, new hardware or broadcast acceptance, or PDF/UA and full assistive-technology review.

[Release and downloads](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.2.1) · [Signed Windows MSI](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/Townlight-Windows-x64-1.9.2.1.msi) · [Acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/ACCEPTANCE-Windows-1.9.2.1.md) · [Windows staff workflow guide](https://townlight.org/manuals/windows-staff-workflows.html)

### Earlier release: Windows 1.6.0.1 Beta 1

The table lists selected synthetic workflows recorded in the original [Windows 1.6.0.1 Beta 1](https://github.com/townlight/townlight/releases/tag/townlight-beta-1) Sandbox run. Station’s later delivery had [separate Windows 1.6.0.1 acceptance](https://github.com/townlight/townlight/releases/tag/townlight-beta-1-station-delivery). The [Windows 1.8.0.1 acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.0.1/ACCEPTANCE-Windows-1.8.0.1.md) recorded the workflows and upgrade path exercised on the previous 1.8.0.1 MSI.

| Product | Recorded result | Precisely exercised |
|----|----|----|
| Core | PASS | Normal empty-profile setup; canonical activation; UI-created staff and sign-in; staff denied user administration; coherent backup, mutation, restore, Start/Check and retained/absent record readback. |
| Records | PASS | Intake, note, original attachment/readback, separate release copy, explicit release decision, draft/approval, approved response and release package exports, fulfillment/readback and native workspace. |
| Meetings | PASS | Meeting/agenda, packet assembly, motion/vote, supplied transcript, reviewed/adopted minutes, restricted local archive and proceedings readback; Code decision integration. |
| Code | PASS | Synthetic official source import, exact citation/history/export; proposal into Meetings, recorded adoption and separately codified version; native connection readback. |
| Zoning | PASS | GeoJSON/PostGIS import, cited dimensional rule, parcel answer, staff review/history/snapshot and native workspace. |
| Planning | PASS | Adopted source import with neighborhood, saved/reviewed analysis and snapshot, persisted initiative/history and draft amendment, public explorer neighborhood readback and native workspace. |
| Permitting | PASS | Retained requirement import, source-grounded materials/pathway/timing, saved intake/review, separate hash-checked Records copy and private handoff; contact exclusion; native workspace. |
| Inspections | PASS | Retained original/hash, supplied observations and voice summary, saved/reviewed case/readback, separate exact Records copy and private handoff; address exclusion; native workspace. |
| Station | PASS | Actual native staff session and normally created meeting; headless operator live start/stop, decoded generated audio/video, served hash, private Records readback, idempotent locked original and logout. |

The Windows 1.8.0.1 acceptance covered the tested installation paths and selected synthetic workflows, including Boards & Commissions, Contracts, and Procurement. Earlier results applied to their original builds. City field acceptance, physical equipment and network commissioning, Station automatic provisioning, and comprehensive UI and role coverage were outside the 1.8.0.1 checks.

## Terms of service and license

### Scope and status

These terms describe the Townlight Beta 1 software and this documentation package. This is a public beta software distribution. It does not create a hosted-service subscription or a city deployment agreement. No uptime commitment, support response time, indemnity, data-processing agreement or paid service is created by these documents. A separate signed agreement, if any, governs services it actually provides.

### Software license and rights

Current Townlight-owned distributions identified in this release are licensed **Apache-2.0** for code and **CC BY 4.0** for documents. The full license is supplied with this documentation and with the source companion. The license governs rights to use, copy, modify and convey the covered software; these operational terms do not add restrictions to those rights. Historical grants and dependency licenses retain their own terms. CivicCast remains a separate product and is not relicensed by this documentation work.

When conveying covered software, retain applicable notices and provide the corresponding license and source information. The companion archive identifies the source for this release; a link to a different public branch is not a substitute for the matching source. Read the supplied license for the complete conditions. See the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) and the [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/).

### Data ownership and access

Importing a document does not transfer its ownership or grant permission to publish it. The operating organization controls its accounts, access decisions, lawful source use, retention and review/release policy. Keep resident information, credentials, private notes and restricted evidence in their authorized locations. Documentation examples contain fictional data. No real city account, credential or record is required to exercise these examples in an isolated test environment.

### Local operation and external processors

The accepted beta workflow is local and uses named staff accounts. Station has separate storage and credentials. Configure backup destinations and optional model/network providers deliberately. A configured external provider may receive submitted prompts, images or audio according to that configuration and provider’s terms; this documentation does not promise that every optional configuration is offline. An email outbox or local public view does not establish external delivery or an internet deployment. This static documentation site has no analytics, account collection or remote font dependency.

### Staff decisions and source applicability

Staff verify the jurisdiction, source currency, permissions, citations and proposed audience. Model output and generated guidance require review. No draft is automatically an official legal interpretation, zoning determination, permit approval, fee assessment, enforcement notice or records-release decision. Official permit fee authority remains with the adopted source and responsible organization; imported amounts do not become a new authoritative calculation.

### Beta operation and recovery

Windows 1.13.0.3 was tested for fresh installation and in-place upgrade from 1.13.0.2. Upgrade paths from versions other than 1.13.0.2 are unverified. Station is configured during Townlight first run. Keep backups and original evidence. Test your physical equipment and network and service configuration before relying on them. See the [acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md) for the tested paths.

### Warranty and liability

The covered software’s warranty and liability conditions are those in sections 7 and 8 of the supplied Apache License 2.0 and any applicable separate written undertaking. This documentation creates no additional warranty or limitation beyond those terms. Third-party software is subject to its retained license notices. Nothing here removes rights that applicable law makes nonwaivable.

### Support and incident reporting

Use the project’s existing SUPPORT and SECURITY guidance for its matching repository. Report reproducible behavior with the version, operation and redacted logs. Do not put credentials, resident records or unredacted evidence in a public issue. Coordinate sensitive reports through the channel designated in SECURITY. No new support address or service commitment is invented here.

### Ending a beta exercise and document changes

When an organization ends testing, it controls retention/export and removes access according to its policy. Uninstall may retain data; back up and inspect the selected removal options. Ending an exercise does not revoke rights already granted by the Apache-2.0 license. Later software/documentation versions must identify their changed release and scope; historical receipts retain their original identities. These terms do not claim that a city has accepted a contract merely by reading a manual.

## Glossary

| Term | Meaning |
|----|----|
| Approval | An explicit authorized decision on the saved text/artifact. It is separate from saving or attachment. |
| Canonical record | The owning product’s retained identity and saved version, rather than an editable copied label. |
| Composition | The selected set of desktop modules; the profile labeled Townlight Inspections candidate (it installs all 23 modules) is the profile Windows 1.13.0.3 installs. |
| Corresponding source | The source/build material matching the delivered covered program, subject to its license. |
| Derivative / Records copy | A separately prepared document with its own intended audience and hash. |
| Hash / SHA256 | A fingerprint of exact bytes. It detects change; it does not establish legal authority. |
| Idempotency | Repeating the same identified request has the same intended effect; changing its payload can be refused. |
| IPC | The native desktop command boundary between its browser interface and Rust host. |
| MCP | Model Context Protocol; the Windows 1.13.0.3 beta exposes no direct product server, while unreleased main adds an operator-controlled, default-off delegated endpoint per module. |
| Original | Retained source bytes. A reviewed derivative does not replace them. |
| Provenance | Source, version, date, actor and relationship information retained with evidence. |
| Revision | An immutable saved version. Later edits do not inherit an earlier review automatically. |
| Snapshot | A fixed audience-specific copy tied to a source/reviewed revision. |
| Station | Townlight’s separate media boundary using a pinned CivicCast-derived engine; standalone CivicCast remains separate. |

## Alphabetical subject index

- **Accounts and authentication** — [Security and permissions](https://townlight.org/manuals/suite.html#security-and-permissions).
- **Agent-Ready Standard** — [Agent-Ready Standard v1.0 (unreleased main)](https://townlight.org/manuals/suite.html#agent-ready-standard-v1.0-unreleased-main).
- **License and source** — [Terms of service and license](https://townlight.org/manuals/suite.html#terms-of-service-and-license).
- **API contracts** — [API and integration examples](https://townlight.org/manuals/suite.html#api-and-integration-examples).
- **Architecture** — [Architecture](https://townlight.org/manuals/suite.html#architecture).
- **Backup** — [Backup recovery and maintenance](https://townlight.org/manuals/suite.html#backup-recovery-and-maintenance).
- **Beta version** — [Beta identity](https://townlight.org/manuals/suite.html#beta-identity).
- **Configuration** — [Configuration and administration](https://townlight.org/manuals/suite.html#configuration-and-administration).
- **Evidence and acceptance** — [Verified workflows and limits](https://townlight.org/manuals/suite.html#verified-workflows-and-limits).
- **Fees and official decisions** — [Terms of service and license](https://townlight.org/manuals/suite.html#terms-of-service-and-license).
- **First run** — [First run](https://townlight.org/manuals/suite.html#first-run).
- **Handoffs and audience** — [Connected workflows](https://townlight.org/manuals/suite.html#connected-workflows).
- **MCP** — [MCP and automation boundary](https://townlight.org/manuals/suite.html#mcp-and-automation-boundary).
- **Originals and provenance** — [Security and permissions](https://townlight.org/manuals/suite.html#security-and-permissions).
- **Recovery** — [Backup recovery and maintenance](https://townlight.org/manuals/suite.html#backup-recovery-and-maintenance).
- **Request pile** — [Daily workflow](https://townlight.org/manuals/suite.html#daily-workflow).
- **Staff procedures** — [Daily workflow](https://townlight.org/manuals/suite.html#daily-workflow).
- **Station configuration** — [Configuration and administration](https://townlight.org/manuals/suite.html#configuration-and-administration).
- **Technical stack** — [Technical specifications](https://townlight.org/manuals/suite.html#technical-specifications).
- **Troubleshooting** — [Troubleshooting](https://townlight.org/manuals/suite.html#troubleshooting).

### Operating subject links

- **Existing product operating guides** — [Existing product operating guides](https://townlight.org/manuals/suite.html#existing-product-operating-guides).

## Source and document control

This edition is authored from the immutable corresponding-source companion, the generated installed-domain schema and the retained workflow receipts. Component version numbers are retained. The published MSI has its own new hash and signing receipt. Historical release tags and their artifacts remain unchanged.

- [Source inventory and file hashes](https://townlight.org/reference/source-inventory.json)
- [All component metadata](https://townlight.org/reference/component-metadata.json)
- [Installed domain OpenAPI](https://townlight.org/reference/desktop-domain-openapi.json)
- [Workflow matrix](https://townlight.org/reference/workflow-matrix.json)
- [Full Apache-2.0 text](https://www.apache.org/licenses/LICENSE-2.0.txt)

## Set up and operate Station

### Clerk and operator

1. Install Townlight and complete normal first-run setup with the profile labeled Townlight Inspections candidate (it installs all 23 modules) or a custom selection that includes Meetings and Records (Station is bundled). Finishing setup provisions the bundled recorder, a private database and Windows sign-in task. No PostgreSQL, Python or media-runtime installation commands are needed. Existing installations use Settings → Modules → Townlight Station → **Set up meeting recording**.
2. Keep Windows signed in and the computer awake while recording. The recorder runs in that user's device-access session, independently of the Townlight window. It is not a multi-user server or a full public, educational and government (PEG) access television station. Closing the recorder tab does not stop a recording.
3. Sign in with an existing authorized staff account. From Meetings choose **Open / reconnect to meeting recorder**. Select a meeting and its agenda items. In input setup, find devices, choose one camera/capture device and one microphone, and save. Record a ten-second input test, then play it to check the picture and sound; the meter responds during playback. This test clip is temporary and is not a canonical meeting record. Windows camera/microphone privacy settings and exclusive device use still apply. Configured UDP MPEG-TS input remains supported.
4. Start the meeting recording. The default duration limit is eight hours, with a 64 GiB file limit and at least 1 GiB reserved disk space. Admission estimates the configured duration and bitrate. Free space is monitored while recording; low space or a limit requests a graceful stop and displays the reason. These are configured limits. Plan space for the recording, its Records copy and backups. Sleep, sign-out, power failure and unavailable hardware can interrupt capture.
5. An open operator page renews its fifteen-minute session against the current Townlight staff authority. Sign-out, revoked permissions and the underlying staff-session expiry still take effect. Reopen from Townlight to reconnect to an existing recording; reconnect never starts a second recording. Select **Stop recording** to drain and finalize the file.
6. After completion, an authorized Records user selects a request and explicitly attaches the recording. Records streams a separate managed copy and verifies SHA-256, size and provenance; files up to 64 GiB are accepted subject to available space. Attachment is not public release. Review, redaction and publication remain separate Records decisions.

### Administrator and recovery

Station setup uses bundled native dependencies and its existing pinned CivicCast media implementation; it never starts or changes CivicCast or CivicCast Lab. Station runs as a background recorder for the signed-in Windows account, with a private database and a local service that is not exposed to the network. Townlight's existing staff authority remains on its configured Suite origin. Protected settings and database credentials remain in the recorder data directory, under the selected city data location. Setup refuses unrelated nonempty storage or an unrelated task with the same name. Retry setup after correcting readiness errors; inspect the private background, PostgreSQL, API and worker logs when needed.

Use **Check recorder readiness**, **Back up Station**, and **Restore Station backup** in Settings → Modules. Finish queued and active recordings before backup or restore. Backups contain a PostgreSQL dump, recording/ingest files, saved source choices and a SHA-256 member manifest; they omit credentials and native executables. Restore verifies the members, creates a pre-restore recovery copy, and restores into this installation's separately protected database. Recheck input selection afterward. A Suite backup includes a coherent Station backup when paired; it does not copy the running Station database or its secrets. Suite restore preserves that live private directory and applies the included Station backup separately.

```mermaid
flowchart LR
    Staff[Existing Townlight staff authority] --> Operator[Station operator]
    Camera[Camera and microphone or UDP feed] --> Recorder[Per-user background recorder]
    Operator --> Recorder
    Recorder --> Private[Private Station database and recording]
    Private -->|Explicit hash-verified attachment| Records[Records managed copy]
    Records --> Review[Separate review and release decision]
```

## Station live and recorded delivery

Station now offers two explicit delivery paths. During a live recording, staff may select an administrator-configured encrypted SRT feed to the separate CivicCast product. The public, educational and government (PEG) operator controls local cable take-to-air. After completion, staff may approve an upload copy to the Station-configured YouTube account, select its title and visibility, and inspect the durable receipt. The private canonical recording and existing Meetings → Station → Records handoff remain independent.

<img src="https://townlight.org/assets/station-delivery-architecture.svg" class="flow" alt="Station live delivery and completed video uploads" />

These paths reuse the pinned CivicCast media and YouTube client code. A separate sender isolates network backpressure from capture, and a separate upload worker prevents long uploads from blocking recording. YouTube starts no live broadcast here. Standalone CivicCast has separate installation, identity, storage and operator control.

Administrators run the Station database update. Then they set up the YouTube sign-in and the passphrase for the live video feed. Only Station uses these. Existing component versions are retained. Preparation failures can be explicitly retried; uncertain external uploads require manual reconciliation and are never silently duplicated. No real credentials or external video publication are used in synthetic development acceptance.

See [the Station manual delivery section](https://townlight.org/manuals/station.html#completed-recordings-on-youtube-and-live-civiccast-coverage) for full staff steps, architecture, configuration, API request examples, permissions and recovery. Existing eight-product workflows are unchanged; their accepted evidence is retained rather than presented as a new run.

## Delivery subject index

- [CivicCast live feed](https://townlight.org/manuals/station.html#completed-recordings-on-youtube-and-live-civiccast-coverage)
- YouTube: explicit completed recording upload; visibility; receipt and reconciliation.
- Database schema update: durable upload intent; existing evidence retained.

<div class="section" aria-label="Resident portal">

The resident portal is deployed separately. See the [Townlight Portal Guide](https://townlight.org/manuals/portal.html) for its workflow and acceptance limits.

</div>

## Townlight Data (Windows Suite)

1. Open Staff > Data with Contracts grant.
2. Select signed agreements; preview contract ID, title, vendor name, start and expiration. Staff notes, renewal fields and signed attachments are excluded.
3. Local admin reviews and checks confirmation, then Publish to queue.
4. Refresh to see acknowledged/delivered status.
5. The app retries while the configured portal is unavailable.
6. Visit `/datasets/` at the configured portal for CSV, JSON and dictionary.
7. To correct, prepare and publish a new revision. To take offline, confirm Withdraw and wait for delivery.

The Windows 1.13.0.3 beta retains Data, Budget, and Grants, which were first bundled in Windows 1.9.3.1.

## Townlight Budget (Windows Suite)

1. In Staff > Budget, enter fiscal year and use **Import budget CSV** with header `department,account_code,description,prior_year_amount,proposed_amount` and dollar amounts such as `1234.56`. Correct any row errors and reimport. An invalid file creates no revision.
2. Select the saved revision, verify totals, and **Save finance review** using a named staff account with Budget access.
3. **Download hearing attachment** to create `budget-revision.txt`. In Meetings, open the saved hearing, assign the agenda item, include that exact attachment as a public candidate, preview, and approve the public packet.
4. In **Capture a motion**, supply hearing meeting ID and agenda item ID. Record the council roll-call vote.
5. As a clerk or local administrator, select the saved evidence in Budget and record the carried result and resident summary.
6. With a configured publisher, a local administrator selects **Queue adopted budget for publication** and checks the public Portal Datasets view for the CSV and summary.

The Windows 1.13.0.3 beta retains Data, Budget, and Grants, which were first bundled in Windows 1.9.3.1.


## Townlight Grants (Windows Suite)

1. In Staff > Grants, enter the opportunity title, funding area, deadline, project name and city need. Select the adopted Budget revision, signed Contract and saved Records request from the lists. Confirm all three before creating the case.
2. Open the case and save an assignment to an active named city staff member or local administrator. Read the triage, eligibility factors and application outline as staff workpapers.
3. Record the review note. After the city confirms the award, record the award reference, amount in cents, report due date and reporting frequency. Check the generated calendar against the signed award.
4. Save the report completion note, close the case and select **Download verified archive**. Reopen the case to retrieve the same SHA-256-verified JSON and check the three source references.

Grants records staff decisions and timestamps. Funder applications, awards and reporting submissions take place outside Townlight.
