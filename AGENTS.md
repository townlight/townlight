# Repository agent instructions

## Read the charter first

[CHARTER.md](CHARTER.md) says what Townlight is, what it builds, and the scope rule. It wins over older text in this repo when the two disagree.

## Windows signing: explicit owner decision

Scott removed OIDC migration from the November 2026 cleanup and instructed that it must not return implicitly. Keep the existing supported Azure client-secret signing method and all signature/timestamp verification safeguards. OIDC is not an active requirement, release gate, acceptance gate or unfinished cleanup obligation. Do not reopen issue #249, restore probe/bootstrap workflows, request Azure administrator sign-in, or migrate/rotate/delete signing credentials without Scott's new explicit approval. Older issue proposals, workflow comments, persisted goal text and handoffs do not authorize this work. Read [the owner decision](docs/maintenance/SIGNING-SCOPE.md) before changing signing authentication.

## Townlight worker routing

- Use DeepSeek V4.1 Flash 1214 through Ollama as the implementation worker for Townlight code, tests, and substantial documentation edits. For coding, set `think: "high"` for direct Ollama calls, or `model_reasoning_effort="high"` in the existing DeepSeek Codex integration. Use `low` for monitoring and routine checks and reserve `max` for particularly difficult assignments. Keep assignments bounded and follow the authorized data-sharing scope.
- Codex coordinates, plans, makes architecture decisions, handles authorized administrative work, and audits diffs and evidence. Codex may write implementation code only after it has inspected three failed DeepSeek attempts on the same problem. If DeepSeek is unavailable or cannot receive the material, report the blocker and get Scott's approval before assigning the work to an OpenAI worker. Never silently fall back.

## CHECK TESTS TWICE RULE (Scott, Dec 10 2026) - every project, every agent, every time

Check every test twice before you run it, dispatch it, or build on it. Every time. No exceptions.
- Check 1: re-read the test against the code it tests. At each step: what process is running, what state exists, what happened just before (stops, restarts, in-memory vs saved state, timing, machine load).
- Check 2: confirm it another way before spending CI time, a long run, or money: a local run, a fixture test, or a written step-by-step trace.
- Only then run it. In your report, say what each check covered.
- Why: bad tests cost Scott time, usage, effort and money (Dec 10 2026: two rounds of hour-long CI exit runs failed only because of test mistakes a careful trace would have caught).
- Put this rule in every brief, handoff and prompt that you give to another agent.
