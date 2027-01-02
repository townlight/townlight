# Townlight FAQ — current Windows guide

## Windows 1.13.0.3 beta

**Where do I download Townlight?** Use the [signed Windows x64 installer](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/Townlight-Windows-x64-1.13.0.3.msi) and [matching checksums](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/SHA256SUMS-Windows-1.13.0.3.txt). Begin setup with the [suite manual](USER-MANUAL.md).

**How do the three department workspaces connect to Townlight?** The [department workflow guide](docs/windows-utilities-library-elections.md) covers cited replies on the original 311 case, Library program announcements, and Elections checklists and corrections. It explains the staff approvals, resident portal and email, and Records archives. The [operator guide](docs/windows-311-communications-parks.md) covers 311, Communications, and Parks.

**What changed in 1.13.0.3?** Townlight for Windows 1.13.0.3 is a feature update. It adds the Request pile and draft answers to Townlight Records on Windows: a clerk can bring in public records requests from email files, lists, or a read-only mailbox, count due dates under the Colorado and Massachusetts records laws, and draft, approve, and send answers one request at a time. It adds released-before copies, a requester's private page for requests sent from the town website, and optional local-AI help to find repeat requests (off until an administrator turns it on). Townlight Safety 0.1.1 is included as an unpublished `inspections-preview` candidate: it stores approved public information, training records, and aggregate statistics, excludes criminal-justice information, and is not police records. The city website gets fixes for Parks, 311, email preferences, meeting captions, and public records requests. Security fixes stop the Resident/Public walk-up screen from showing other people's records requests and clear staff data when switching to Resident/Public. Townlight Core is 1.3.0.dev4, Townlight Records 1.8.3, Townlight Meetings 1.0.9, and Townlight Code 1.0.11. No module version changed from 1.13.0.2.

**What did the installed checks cover?** Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data. See the [acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md).

**Does Townlight expose an agent or MCP interface?** Townlight follows the [ForkCommons Agent-Ready Standard v1.0](https://github.com/forkcommons/.github/blob/main/docs/AGENT-READY-STANDARD.md). The signed Windows 1.13.0.3 beta ships Townlight Core 1.3.0.dev4, which provides Level 1 (install manifest and documentation) only and has no agent endpoint. The next Windows release adds **Agent Access**: one MCP endpoint at `POST /api/v1/agent/mcp` on the Townlight computer, with tools for all 22 department parts. It is off until an administrator turns it on and makes a key in **Settings**. An agent can look and save drafts. People approve, release, publish, send, pay and delete. See the [Agent Access guide](docs/windows-agent-access.md). On unreleased `main` (Townlight Core 1.3.0.dev6), each separate module service adds `/robots.txt`, `/llms.txt`, `/api/v1/public/openapi.json`, operator-controlled policy and token routes, an audit log, and a default-off delegated MCP endpoint at `POST /api/v1/agent/mcp`. Staff decisions, approvals, releases and publication remain human-only. See [docs/AGENT-API.md](docs/AGENT-API.md).

## Shared meeting imports · Windows 1.8.1.1

Windows 1.8.1.1 added shared meeting imports for 31 source families, with 34 supported source/format pairs. Installed Windows Sandbox checks exercised preview, save and durable readback using public captures and fixtures, plus the documented Townlight handoffs. These checks do not establish automatic discovery on every live portal or a complete retest of every module.

[All 31 sources, formats and handoffs](https://townlight.org/manuals/meeting-imports.html) · [Installed acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.1.1/ACCEPTANCE-Windows-1.8.1.1.md).

Windows 1.8.1.1 had fresh-install acceptance. An in-place upgrade to 1.8.1.1 was not exercised. The previous Windows 1.8.0.1 release tested upgrade from 1.7.2.1; that result applies to 1.8.0.1. Before an existing-city evaluation, back up city data and settings, close Townlight, keep the existing %LOCALAPPDATA%\CivicSuite profile, and use the same Windows account. Keep the prior installer and a restore path. Station continues to use its separately configured service.

The accepted MSI contains Townlight Runtime 0.3.1 and Meetings 1.0.6 distributions. Its health version strings still report Runtime 0.3.0 and Meetings 1.0.5. Default-branch source corrects those display strings; the signed MSI and its exact build source remain unchanged.


**Where can I get the historical release?** Get [Windows x64 beta 1.8.1.1](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.1.1/Townlight-Windows-x64-1.8.1.1.msi) and the matching checksum from the [GitHub release](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.8.1.1). Follow the [suite manual](USER-MANUAL.md).

**How do I get Boards & Commissions, Contracts and Procurement?** Choose **Townlight Inspections candidate** during Windows setup. This profile installs all 23 modules. Use the existing clerk, city-staff and local administrator roles described in the [staff guide](https://townlight.org/manuals/windows-staff-workflows.html).

**Can I upgrade?** Back up the city profile and data, close Townlight and run the MSI. Open Townlight under the same Windows account. The supported upgrade tested here starts with 1.7.2.1. See the [exact signed MSI acceptance](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.1.1/ACCEPTANCE-Windows-1.8.1.1.md) for the observed results and older-version limits.

**How does Station start?** Configure its separate local service as described in the [Station manual](https://townlight.org/manuals/station.html).

**Which workflows were checked on this release?** The [acceptance summary](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.8.1.1/ACCEPTANCE-Windows-1.8.1.1.md) lists new Windows installation, upgrade, authorization, staff workflow and restart evidence. The [suite status](STATUS.md) lists the shipped modules. Software capabilities and their boundaries are documented in the suite and product manuals.

## Historical status and FAQ reference

Earlier status/version statements below describe their recorded date and are superseded by the current guide above. Use the current guide above for Windows downloads and setup.

# Townlight FAQ

## Records + Meetings + Code + Zoning 1.4.0-beta.1 public beta

Published October 21, 2026. Four connected Townlight products run locally through
bundled Python services and PostgreSQL, with Core, Notice and Access supporting
them. This is a bounded Windows public beta, not general availability or completion
of the full municipal suite.

[Download the signed Windows installer](https://github.com/townlight/townlight/releases/tag/townlight-records-meetings-code-zoning-v1.4.0-beta.1) ·
[Signed acceptance and limits](docs/installer/townlight-zoning-beta1-signed-acceptance.md) · [User manual](USER-MANUAL.md)

Records-only remains the installation default. Explicitly select **zoning-beta**
for Records, Meetings, Code and Zoning. Existing saved selections are preserved;
**city-core** continues to select Records, Meetings and Code without Zoning.
Planning, Permitting and Inspections are not enabled by zoning-beta.

Zoning imports staff-supplied EPSG:4326 GeoJSON bundles using PostgreSQL
17.10/PostGIS 3.6.2. Cited rules, human corrections, permitted Meetings history and
explicitly public immutable Zoning snapshots connect to Records with source
history and hashes preserved. Private notes remain protected. Answers are
informational, not zoning determinations, permit approvals or legal advice.

The exact signed MSI and embedded EXE passed independent signature/hash checks,
fresh installed workflows, populated signed 1.3 upgrade, backup/restore and
retained-data uninstall. Optional local AI is not required for these deterministic
workflows. Human response approval and final export remain separate from attaching
a source; no automatic public publication is introduced.

## Previous published Townlight beta

The connected **Records + Meetings 1.2.0-beta.1** release passed final signed
installed workflows, Records beta.3 upgrade, recovery and retained-data uninstall.
Its explicit `meetings-beta` choice includes Core,
Records, Meetings, Notice and Access. Records-only remains the default; Code is
not part of this update. Follow the [acceptance record](docs/installer/townlight-records-meetings-beta1-acceptance.md),
not a version label alone. Earlier Records releases remain preserved.

The active product is a bounded connected beta, not a released full suite.
Default fresh Windows setup includes Core, Records, Notice, and Access;
explicitly choose `meetings-beta` to include Meetings.
The model is optional: deterministic Records work can use **Continue without
local AI**. Successfully changing response text needs fresh human approval
before export; failed generation and unrelated edits preserve approval.

Use the current [Records manual](USER-MANUAL.md) and [release status](STATUS.md).
Install only the exact signed MSI identified by completed acceptance evidence
after publication approval. Both the MSI and desktop EXE must have valid,
timestamped signatures matching the publisher identity in the release receipt.
Older beta.2 drafts are preserved but not accepted releases.

After explicit administrator activation, Records uses bundled Python/PostgreSQL.
Upgrade preserves historical work through validated import; old JSON becomes
read-only evidence, not a fallback for new work. See the manual before upgrading.
Code and broader city-core convergence are not delivered by this update.

## Historical city-core FAQ

The older product names, package versions, and download directions below are
historical predecessor guidance, not current Townlight Records instructions.

**Last verified:** 2026-07-02 (townlight-windows-local-v1.0.2)

This FAQ is for civic operators (city CIO, clerk, IT lead, attorney, procurement officer) evaluating whether Townlight is right for them. For engineering-level questions, see [CONTRIBUTING.md](CONTRIBUTING.md). For module-by-module status, see [STATUS.md](STATUS.md).

---

## How does a Windows operator actually install city-core? (start here)

The supported operator path is the **Townlight Windows Local "city-core" desktop app**: a single Tauri/WebView2 MSI installer (about 1.65 GB) that you run like any normal Windows program. It bundles a portable PostgreSQL 17 with pgvector and a portable Ollama runtime. There is **no Docker, no WSL, no terminal, and no developer tooling** on this path.

**Where to download:** get `Townlight_1.0.2_x64_en-US.msi` from the current release tag, <https://github.com/townlight/townlight/releases/tag/townlight-windows-local-v1.0.2>, and verify its SHA-256 before running: `bbdeb1b69e846d3ccb8c961502f4b2f158e92623e7bf4dfa9d4c4bf2f9a0fd02`.

What an operator does:

1. Run the MSI on a 64-bit Windows 10/11 machine that has WebView2.
2. Follow the installer screens.
3. Open Townlight and complete first-run setup (city profile, first Townlight admin, backup folder).
4. At first run the app downloads the pinned Gemma 4 12B QAT model (about 6.97 GB) from Hugging Face and verifies its checksum before AI workflows turn on. After that the model is local; no cloud account is needed.

Recommended machine: **32 GB RAM** (16 GB is a workable minimum; the local model needs about 6.7 GB resident at runtime on top of Windows, PostgreSQL, and services, and 32 GB leaves headroom for the local database and the generation context) and **at least 15 GB free disk** (1.65 GB MSI + about 7 GB model + data/backup headroom; the installer enforces a 15 GB floor for the model download).

The current release is **[townlight-windows-local-v1.0.2](https://github.com/townlight/townlight/releases/tag/townlight-windows-local-v1.0.2)** (Latest; it supersedes v1.0.1, which superseded v1.0.0; the earlier first-run-fix prerelease is retired). For the full step-by-step, see [docs/installer/operator-walkthrough.md](docs/installer/operator-walkthrough.md).

This is a **GA candidate, open for public beta**: feature-complete for city-core and validated end-to-end on a clean machine. The MSI is Authenticode code-signed via Azure Trusted Signing. Because the certificate is new, Windows SmartScreen may still show *"Windows protected your PC"* on first run — click **More info**, confirm it shows a **verified publisher** (not "Unknown Publisher"), then **Run anyway** (see [docs/troubleshooting.md](docs/troubleshooting.md#windows-smartscreen-when-you-run-the-installer)). You can download and use it now for real hands-on evaluation and early adoption. It is still a **beta** — **not yet production-, city-, or procurement-ready** — so do not run your city's system of record on it yet.

<a id="can-my-city-rely-on-townlight-for-live-operations-today"></a>

## Can my city rely on Townlight for live operations today?

**No.** The honest current package is the city-core beta installer profile (version labels reconciled with what actually works): Townlight Core v1.2.0, Townlight Records v1.7.3, Townlight Meetings v1.0.4, Townlight Code v1.0.8, Townlight Notice v0.2.0, Townlight Access v0.4.0, and the suite installer. That profile has current install-lifecycle testing on Windows — the same operating system it ships for (older Linux lifecycle evidence is historical) — plus first-run browser QA, green PR CI, and audit-full evidence with zero unresolved Blocker or Critical findings in the active run record.

That is still a bounded beta package. It is **not city-ready, not procurement-ready, not production-ready, not macOS lifecycle certified, and not a full-suite release**. Townlight Access v0.4.0 joined city-core as the sixth module on 2026-06-29 (a follow-up in-depth review qualified it for city-core, reversing the 2026-05-23 "needs work" demotion — a failed depth review); the current v1.0.2 MSI installs all six city-core modules — **the Townlight Access module code, database schema, and write-token secret are bundled, and its on-screen Accessibility workflow tab, with three local-AI tools, ships in the desktop UI as of v1.0.2** (see [historical Access review](docs/audits/civicaccess-citycore-deep-read-2026-06-29/FINAL-REPORT.md)). Townlight Zoning, Townlight Planning, Townlight Permitting, and Townlight Inspections remain queued Tier 2 modules on corrected version labels (versions lowered to match actual maturity).

Any vendor or integrator claiming a completed Townlight municipal deployment or a full-suite operational release is making a claim the project docs do not support.

## What is the difference between a "release tag" and a reliable operator package?

A release tag means a repository has a version label on a commit. A reliable operator package means the exact package has evidence: lifecycle install and repair, clean verification, browser-tested user flows, security and version checks, documented limitations, and CI/audit evidence.

Townlight has many tags. Only the scoped package evidence in [STATUS.md](STATUS.md), [docs/release-recovery-status.md](docs/release-recovery-status.md), and the active run record should be treated as current truth.

<a id="can-i-install-only-one-module-say-just-townlight_meetings-without-the-rest"></a>

## Can I install only one module, say just Townlight Meetings, without the rest?

In principle, yes. The dependency rule is: every module depends on `townlight_core`; modules do not depend on each other except where noted (for example, `townlight_code` depends on `townlight_meetings` for adopted-ordinance handoff intake). A single-module install is a supported design goal.

In practice, use the installer profile that has evidence for your evaluation. Clerk-Core has a bounded starter installer lineage for Townlight Core, Townlight Records, and Townlight Meetings. City-core is the active beta profile (version labels reconciled with what actually works) that adds Townlight Code, Townlight Notice, and Townlight Access. The Tier 2 land-use modules are not part of city-core today.

## What does a civic operator need to run the city-core beta?

The operator path is the Windows Local "city-core" desktop MSI. You need:

- A **64-bit Windows 10 or 11** workstation with **WebView2** present (WebView2 ships with current Windows; the installer relies on it for the desktop shell).
- **32 GB RAM recommended (16 GB is a workable minimum).** The local Gemma 4 model needs about 6.7 GB resident at runtime on top of Windows, PostgreSQL, and the bundled services; 32 GB leaves comfortable headroom for the local database and the generation context.
- **At least 15 GB free disk.** That covers the roughly 1.65 GB MSI, the about 7 GB model download, and data/backup headroom. The installer enforces a 15 GB floor before it will download the model.
- **Permission to install normal Windows desktop software**, and a stable internet connection for the first-run model download (about 6.97 GB from Hugging Face) unless IT has already staged the model file.
- Access to city documents for representative, non-production evaluation.

You do **not** need Docker, WSL, a terminal, a developer account, cloud accounts, SaaS subscriptions, vendor relationships, or per-seat licensing. PostgreSQL 17 with pgvector and the Ollama model runtime are bundled portably inside the app. If the installed app ever asks for Docker, WSL, terminal commands, or manual config-file edits, that is a Windows Local release-blocking bug, not an operator step.

**Legacy developer/CI path (not the operator path):** the project also keeps a Linux/Docker lifecycle as a developer and CI proof path only. That path uses Docker Engine on Linux (with Docker Desktop and WSL 2 on Windows/macOS) and larger build-host resources, and it is the source of the older "8+ cores, 32 GB RAM, 60 GB disk, Docker/WSL" guidance. It exists to prove builds in CI; it is never how a clerk or city IT operator installs city-core. If you are a city operator, ignore the Docker/WSL path and use the Windows Local MSI above.

## What is the suite launcher?

If you installed the Windows Local desktop app, the desktop app itself is your front door: a clerk opens Townlight from the Start menu like any other program and works entirely inside that window. You will not see a separate "launcher" page on this path.

The suite launcher is a browser page that belongs to the separate Docker/server profile (the developer and CI path described above, not the operator path). In that profile it gives staff, resident, and IT-admin views over the locally running services. It is useful for operator orientation and QA state checks, but it is **not** a claim that Townlight has completed municipal SSO, shared identity federation, or a cross-city managed service.

## How do I know an installer package is the one I should test?

Use the live trust path, not stale committed artifacts:

1. Check the active run evidence path named in [README.md](README.md) and [STATUS.md](STATUS.md).
2. Verify the generated `SHA256SUMS` or release-manifest hash for the artifact you are about to run.
3. Confirm the package came from the official Townlight repo or the recorded local run evidence.
4. Confirm source pins in `installer/modules.json` match the vendored source commits for Townlight Core, Townlight Records, Townlight Meetings, Townlight Code, Townlight Notice, and Townlight Access.
5. For module release assets, verify the published SHA256 and attestation assets recorded in each module's release evidence.

Do not restore old `installer/dist` artifacts unless the maintainers explicitly decide that the prior committed artifacts should be revived. The default is live regenerated artifacts with evidence paths.

<a id="why-are-some-modules-called-civiccourt-assist-and-others-bare-civiccourt"></a>

## Why are some modules called "Townlight Courts" and others bare "Townlight Courts"?

Both names refer to the same thing: Townlight Courts, a planned specialized-tier module. The "Assist" / "Bridge" / "Research" suffix is the canonical product name when the module is named in product and scope material. The bare name is the casual reference used in tier rollout lists. [CONSISTENCY.md](https://github.com/townlight/townlight/blob/main/CONSISTENCY.md) section 3 documents this convention.

Townlight is the city's system of record for the work it covers, including ERP, utility billing, permitting, CAD/RMS, and courts (see [CHARTER.md](https://github.com/townlight/townlight/blob/main/CHARTER.md) section 2). The "Assist" naming is a product name, not a limit on that scope.

## Is air-gapped deployment supported today?

Architecturally yes; verified under the full standard no. Every module is designed to operate without outbound network calls in the default local deployment profile. The Townlight Core sovereignty principles and the module-level "Air-gap behavior" test areas are explicit about this. Treat air-gap as a design target under verification, not as a completed operator claim.

## Can I migrate from Granicus / Legistar / PrimeGov / NovusAGENDA?

Townlight Meetings's spec lists imports from these platforms as priority integrations, and `townlight_meetings` ships local-payload importers for them today. **Local-payload** means: you provide an export file from your incumbent system, and the Townlight Meetings import path normalizes it through Townlight Core's connector contract. This is **not** a live API connection to those vendors. There is no "click here to migrate from Legistar" flow yet. A real migration today is a hands-on exercise with a clerk, an integrator, and exported data files.

<a id="does-townlight_access-satisfy-our-ada-title-ii-compliance-obligation"></a>

## Does Townlight Access satisfy our ADA Title II compliance obligation?

No. **Persisted reviews are advisory clerk support, not a certified accessibility audit.** Townlight Access gives clerks a starting toolkit: WCAG sample review (five deterministic rule checks, plus an advisory analysis drafted by the local AI model when it is ready), plain-language rewrite drafts and multilingual variant drafts (drafted by the local AI model when it is ready, with deterministic sample fallbacks that say so when it is not), accessible form planning, publishing-workflow blockers, ADA Title II review-support planning, and tagged-PDF heading-order checks. Every output is advisory local compute — AI-drafted text is always labeled, never published without human review, and never changes a review's deterministic findings — not a legal or accessibility-vendor determination. Final ADA Title II compliance review must come from a qualified human reviewer or certified accessibility vendor. The same disclaimer is repeated on every page of the in-app Accessibility tab (see Part 1.6 of [USER-MANUAL.md](USER-MANUAL.md)).

<a id="does-townlight-document-any-municipal-live-deployments"></a>

## Does Townlight document any municipal live deployments?

No. There are mock-city test fixtures, demo seed data ("City of Brookfield"), and Docker Compose product rehearsals, but no documented live municipal deployment in the project docs as of 2026-07-02.

## What's the licensing model? Will I owe per-seat fees?

- **Code:** Apache License 2.0. Permissive. You can run, modify, and redistribute. No per-seat licensing.
- **Documentation:** CC BY 4.0. You can adapt and republish with attribution.
- **No telemetry, no per-seat metering, no vendor cloud dependency** by design.

Townlight is unfunded volunteer-maintained open source. There is no paid support contract today.

## What happens if the maintainer disappears?

[SUCCESSION.md](SUCCESSION.md) documents the continuity model. The Townlight GitHub org has two active owners (`scottconverse`, `APirateMonk`). Release credentials, recovery procedures, and minimum-knowledge packets are documented. The license guarantees that even if both maintainers vanished tomorrow, your city would still have the code, the right to use it, the right to modify it, and the right to fork it. The suite's local-first, sovereign-by-design posture explicitly avoids vendor lock-in.

## How do I report a security issue?

Open a private GitHub Security Advisory on the affected repo. See [SECURITY.md](SECURITY.md) for routing. For suite-wide architectural issues, advisories on the `townlight` umbrella are accepted.

## How do I follow progress?

- [CHANGELOG.md](CHANGELOG.md) for umbrella-level changes.
- [STATUS.md](STATUS.md) for the plain-English current state.
- [docs/release-recovery-status.md](docs/release-recovery-status.md) for the gate-passing scoreboard.
- [docs/release-lockstep/downstream-pins.md](docs/release-lockstep/downstream-pins.md) for pinned module/version/source evidence.
- Each module repo's CHANGELOG for that module's actual code changes.

## I'm an engineer. Where do I start?

1. Read [CHARTER.md](CHARTER.md) for the engineering principles.
2. Read [STATUS.md](STATUS.md) to know which modules are real today.
3. Pick the relevant module or installer profile and follow its current README.
4. Run that module's verification gates.
5. Read [CONTRIBUTING.md](CONTRIBUTING.md) for the bug-routing decision tree.

## I'm a procurement officer. What should I tell my city?

That Townlight is a credible open-source civic-tech project under active development, and that it is **not yet ready for production procurement**. A pilot evaluation is reasonable; a procurement decision based on the current state is not.

Re-evaluate after the [release-verification gates](docs/release-recovery-status.md) pass. The recovery-status doc and STATUS.md will tell you when that has happened, repo by repo.
