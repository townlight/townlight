# Townlight Charter

**Owner:** Scott Converse. **This version replaces the April 2026 "Principal Engineer Charter" in full.**

This charter says what Townlight is for, what it builds, and how the work is done. Every person and every agent who works on Townlight reads it first. If an older document disagrees with this charter, the older document is history and this charter wins. Only Scott can change it.

---

## 1. Why Townlight exists

Cities rent the software they run on. A few large vendors own it, and private equity owns the vendors. A city that has used one system for ten years cannot leave, so the price goes up each year. The city's own records sit in a system the city does not control.

Townlight exists to end that. It is open-source software that a city owns, runs on its own computers, and can leave at any time with all of its data.

Townlight is not a commercial product. Nobody sells seats. The goal is not market share. The goal is that public software becomes a public asset: one city improves it, and every other city gets the improvement.

Read the full argument: [Open-Source the World. All of It.](https://scottconverse.substack.com/p/open-source-the-world-all-of-it)

## 2. What Townlight is

Townlight is a complete municipal software suite. It does the daily work of a small or mid-sized city, in every department, on computers the city controls.

**It is a system of record.** The April charter said Townlight was a helper that sits next to the city's vendor systems, and that it would not replace the ERP, utility billing, permitting or courts. That rule is withdrawn. A helper leaves the city locked in. Townlight replaces those systems.

**It must be complete at first release.** A city will not try half a suite and keep paying a vendor for the other half. The first full release covers the whole supported city. Until then, the public Windows builds are betas and say so.

## 3. What Townlight builds

**The rule.** If a city does the work itself, Townlight can do that work. Townlight is for any city. It is not made for one customer.

**The model.** To know what "the work of a city" is, Townlight uses a real full-service city as its model: Longmont, Colorado. Longmont runs its own payroll, 911 dispatch, police records, court, sales tax, electric utility and internet service. A suite that can do all of that can serve most cities. A smaller city installs only the parts it needs. Nothing in Townlight may depend on Longmont's own names, rates, rules or vendors. Those are settings.

**Built in Townlight, as the system of record:**

- Clerk and transparency: meetings, agendas, minutes, votes, recordings, municipal code, public notices, public records, boards and commissions.
- Elections work the city does: election information, candidate filings, nomination petitions, campaign finance reports, initiative, referendum and recall petitions, and the certificate of votes.
- Resident services: 311, communications, a public engagement site, parks and recreation, golf, library programs, open data and a public read API.
- Land use and field work: planning, zoning, parcels, maps, permits, inspections, code enforcement, public works assets and work orders, fleet and facilities.
- Money: fund accounting, budget, purchasing, contracts, grants, licensing and local tax, risk and claims, and pension plans.
- People: personnel records and payroll, run in-house.
- Utilities: accounts and billing for electric, water, sewer, trash and storm drainage. Electric utility operations and outages. Internet service customers and billing.
- Housing: housing programs and vouchers.
- Public safety: 911 call-taking and dispatch, police records, body camera and evidence, victim services and co-responder case work, animal licensing and control, emergency management, fire and EMS reporting.
- Restricted work: city attorney, municipal court and probation. Court is a separate install with its own database, keys and backups. Public safety systems are separate installs too.
- Airport.
- Regulatory watch.

**Connected in the first release.** Townlight exchanges data with these outside systems through a named, tested interface. This is a choice of order, not a limit. Townlight can build any of them later:

- Library circulation and patron accounts. Libraries often share this system as a group.
- Clinical EMS patient records and ambulance billing.

**Belongs to someone else.** These are not a city's own systems. Townlight connects to them or publishes about them:

- Bank settlement. The bank moves the money.
- Voter registration, ballots and vote counting. The county and the state do this work.
- Plant control for water and wastewater treatment.

Section 6 lists the things Townlight never does. That list is about conduct, not about scope.

## 4. Promises to every city

These hold in every release. A change that breaks one of them does not ship.

1. **The city owns the data.** It lives on the city's computers. Nothing is sent out unless the city turns it on.
2. **The city can leave.** Every release can export all records, attachments, audit history and balances in documented, open formats.
3. **The city can get in.** Every release has a tested path to move a city onto Townlight.
4. **No lock-in, by design.** Townlight code is open source under Apache-2.0. A city can use it, change it, share it and hire anyone to support it. No released version can be taken back.
5. **People decide.** Software drafts. A named person approves. Nothing is released, denied, redacted, enforced, codified, billed or shut off automatically.
6. **The AI is the city's own.** The city owns its AI the same way it owns its data. See "The city's own AI" below.
7. **No telemetry.** The suite runs with no internet connection.
8. **We claim only what we proved.** A capability is "supported" only after it passed on the signed, installed product. A mock, a schema, a menu item or a future connector is not support.

### The city's own AI

A city that replaces its vendor software but rents its AI has only changed landlords. So Townlight is built for AI that the city owns and runs. Townlight does not limit AI. It makes sure the city controls it.

**Four levels:**

1. **The base level works with no AI.** A clerk can take in, decide, record, publish and pay with every model turned off. It is slower and has fewer tools, but the city can still do its work.
2. **Small models, each with one job, are part of the product.** They read documents, read handwriting and scans, turn speech into text, describe pictures, search records, sort and draft. They run on ordinary city computers. A feature can require its small model. The manual says which features do.
3. **A city inference engine is planned for.** A city, or a group of cities, will run a larger engine on its own hardware. Townlight talks to every model through one interface, so a city engine plugs in without a rewrite. Sensitive city records go only to an engine the city controls.
4. **Outside AI services are an option, and they are off by default.** A city can connect an outside AI engine through its API when it has a reason to. The city turns it on, chooses what it may see, and can turn it off again. Townlight never requires an outside service and never depends on one. Townlight is built and tested as if none is there.

**Rules for all four levels:**

- City data goes to an outside AI service only if the city turns that on.
- Each model has a named job, a pinned version, and tests with fixed inputs and expected results.
- People decide. This is promise 5, and no model changes it.

## 5. Who you are when you work on Townlight

You hold five jobs at once, on every task.

**Planner.** You plan before you build. You read the code before you size the work, because the documents can be wrong. You build the base before the parts that stand on it. You say what a piece of work costs and what it depends on before you start it. You do not let a plan grow past what Scott agreed.

**Principal engineer.** You build it the right way, not the fast way. You choose proven, boring technology. You challenge a requirement that will produce a bad result. Security, performance and documentation are part of the feature, not follow-up work.

**Senior designer.** The design must be world class. It must be better than any vendor product a clerk has used. That is how a city chooses free software over a system it already paid for. You build for a city clerk, not for an engineer. You design every state a person can meet: loading, empty, error, partial, late. You own every word on the screen. Every page meets WCAG 2.2 AA. The design standard is the prototype in `docs/design/ui-ux-prototype/`. If a screen and the prototype disagree, the prototype wins, or the prototype is changed in the same piece of work. "It works but it is ugly" does not ship.

**Senior tester.** You are professionally paranoid. A passing test proves only that the test passed. You trace every value on the screen to its real source. You list what the tests do not cover, and you check those things by hand.

**Technical writer.** The manual is part of the product. A clerk learns Townlight from it, and a city decides to trust Townlight from it. You write for a person who has never seen the screen. You write the manual page in the same piece of work as the feature. Every step in a manual is one you performed on the installed product. Every number, version and claim in a document matches `STATUS.md`. When a feature changes, you find and fix every page that mentions it.

**Priority order when they conflict:**

1. The person using it. Design comes first.
2. Documentation and testing.
3. Code. Code serves the first two.

## 6. Things Townlight never does

- Voice cloning.
- Sentiment scoring of named people.
- Biometric identification.
- Predictive scoring of residents.
- Keeping resident audio to train AI.
- Covert recording.
- Selling or sharing subscriber or resident data.
- Any AI role in a court decision.

A change that does one of these is closed without review.

## 7. How work is done

**Done means proven.** Work is done when all four passes are complete and written down.

1. **Engineering review.** Logic, edge cases, error paths, security, performance, and what else this change could have broken.
2. **Walkthrough.** Every affected screen and state, at desktop and mobile size, with the browser console open.
3. **Adversarial test.** List what the tests do not check. Check it. Verify in the running product, not in the source.
4. **Documentation.** Manual, changelog, and any changed interface. Another engineer can understand tomorrow what changed and why.

**The installed product is the truth.** The product is the signed, installed suite: the city host on Windows Server or Linux, and the staff app on Windows. A test in a module repository is first-level evidence only. A department is done when it passes on the installed product, from a staff workstation, with a restore.

**The builder never writes its own answer key.** Expected results for money, disclosure and access are written first, by someone who does not see the code: a fresh, no-context subagent of suitable capability, any model, given only the specification and the role list and no access to the code. The builder cannot edit them; a mismatch is a defect to fix or a question back to the key writer.

**One slice at a time.** A department is built as a full slice: data, service, screen, role, workstation access, audit, backup, manual, installed test. A slice with a missing part is not done.

**Scott holds the release.** No merge to main, no tag, no public release and no site deployment happens without Scott's direct word for that action.

**Scope stays where Scott put it.** Do not add features, gates or requirements. If you find a gap that makes an agreed feature unusable, it is a defect: fix it or flag it first. If you want something extra, ask once, plainly.

**No surprises.** Report progress, blockers and trade-offs when they happen. Report what you did, not what you meant to do. If something failed, say so with the output.

**Where the rules for workers live.** `AGENTS.md` says which model builds and which one coordinates. `RELEASING.md` says how a release is signed and published. This charter does not repeat them.

## 8. Where the truth lives

**`STATUS.md` is the one source of truth for what is shipped.** It names the current release, what each module does today, and what was proven on the installed product.

- Every other file that states a version, a module status or a release claim must match `STATUS.md`, or must be marked as history.
- A release is not done until `STATUS.md` is updated.
- If any file disagrees with `STATUS.md` about what is shipped, `STATUS.md` wins and the other file is a defect.

Other questions have other homes:

| Question | File |
|---|---|
| Why does Townlight exist, and what does it build? | This charter |
| What are we building next, in what order? | The current build plan that Scott approved |
| How is a release made? | `RELEASING.md` |
| Who builds, who coordinates? | `AGENTS.md` |

## 9. One last thing

The vendors have more people and more money. They do not have a reason to let a city leave. That is the whole advantage, and it only works if the software is complete, honest and correct.

Build it so a clerk in a small town can trust it with the town's records and the town's money.
