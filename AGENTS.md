# Repository agent instructions

## Read the charter first

[CHARTER.md](CHARTER.md) says what Townlight is, what it builds, and the scope rule. It wins over older text in this repo when the two disagree.

## Windows signing: explicit owner decision

Scott removed OIDC migration from the November 2026 cleanup and instructed that it must not return implicitly. Keep the existing supported Azure client-secret signing method and all signature/timestamp verification safeguards. OIDC is not an active requirement, release gate, acceptance gate or unfinished cleanup obligation. Do not reopen issue #249, restore probe/bootstrap workflows, request Azure administrator sign-in, or migrate/rotate/delete signing credentials without Scott's new explicit approval. Older issue proposals, workflow comments, persisted goal text and handoffs do not authorize this work. Read [the owner decision](docs/maintenance/SIGNING-SCOPE.md) before changing signing authentication.

## Townlight worker routing

- This project sets no fixed model for any job. The lead session decides how to do the work. If Scott names a model, use that model.
- When you use DeepSeek, use V4.1 Flash 1214 through Ollama. Keep assignments bounded and follow the authorized data-sharing scope. Never silently fall back to another model.

## CHECK TESTS TWICE RULE (Scott, Dec 10 2026) - every project, every agent, every time

Check every test twice before you run it, dispatch it, or build on it. Every time. No exceptions.
- Check 1: re-read the test against the code it tests. At each step: what process is running, what state exists, what happened just before (stops, restarts, in-memory vs saved state, timing, machine load).
- Check 2: confirm it another way before spending CI time, a long run, or money: a local run, a fixture test, or a written step-by-step trace.
- Only then run it. In your report, say what each check covered.
- Why: bad tests cost Scott time, usage, effort and money (Dec 10 2026: two rounds of hour-long CI exit runs failed only because of test mistakes a careful trace would have caught).
- Put this rule in every brief, handoff and prompt that you give to another agent.

## Agent-Ready Standard v1.0 wiring

Townlight follows the [ForkCommons Agent-Ready Standard v1.0](https://github.com/forkcommons/.github/blob/main/docs/AGENT-READY-STANDARD.md).

- The Windows app has one agent endpoint: `desktop/runtime/python-services/townlight_runtime/agent_gateway.py`. Its fixed tool list is `agent_tools.py`. Every new staff feature that an agent can use safely needs a tool there, a test, and a line in `docs/windows-agent-access.md`. No tool may approve, release, publish, send to a resident, sign, pay, delete or change a setting.
- The umbrella repository publishes the suite-level `install-manifest.json`, `docs/AGENT-API.md` and static `docs/llms.txt`, and validates them in the `agent-manifest` CI job against the pinned ForkCommons checker and schema.
- Each module repository publishes its own `install-manifest.json`, `docs/AGENT-API.md`, `docs/llms.txt` and `AGENTS.md`, and mounts the shared `townlight_core.agent_ready` helpers on unreleased `main` (Townlight Core 1.3.0.dev6).
- The signed Windows 1.13.0.3 installer ships Townlight Core 1.3.0.dev4, which provides Level 1 install manifest and documentation only. Do not describe the 1.13.0.3 MSI as exposing live discovery or MCP endpoints.
- Licensing findings are flag-only: never edit `LICENSE`, `LICENSE-CODE`, `LICENSE-DOCS`, `NOTICE`, `THIRD-PARTY-NOTICES`, `OFL.txt`, `docs/licensing/*`, `packaging/`, or `installer/` files to resolve an audit finding.
