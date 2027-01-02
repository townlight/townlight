# Townlight Suite Agent API & Discovery Guide

Townlight implements the [ForkCommons Agent-Ready Standard v1.0](https://github.com/forkcommons/.github/blob/main/docs/AGENT-READY-STANDARD.md). This page is the suite-level guide for the umbrella repository; each product repository publishes its own `install-manifest.json`, `docs/AGENT-API.md` and `docs/llms.txt`.

## Release and Main Status

- **Released Windows 1.13.0.3 signed public beta (published 2026-12-27):** Level 1. The signed MSI ships Townlight Core 1.3.0.dev4, which provides the install manifest and documentation only. The installed Windows desktop runtime exposes `GET /health` on loopback (`http://127.0.0.1:15480/health`). It does not expose `/robots.txt`, `/llms.txt`, `/api/v1/public/openapi.json`, `/api/v1/agent/mcp` or Agent Access policy routes, and the desktop/Station boundary exposes no direct product MCP server.
- **Next Windows release (on `main`, not in 1.13.0.3):** the Windows app has one agent endpoint for all 22 department parts: `POST /api/v1/agent/mcp` on `http://127.0.0.1:15480`. It answers only to calls from the same computer. An administrator turns it on and makes keys in **Settings**, **Agent Access**. Keys have `look` (`records:read`) or `draft` (`records:draft`) permission for each part. The [Agent Access guide](windows-agent-access.md) has the steps, the list of tools and the limits. The app also serves `GET /llms.txt` and the policy, token and audit routes below. It does not serve `/robots.txt` or `/api/v1/public/openapi.json`, because it is a staff app and not a public site.
- **Unreleased `main` (Townlight Core 1.3.0.dev6), separate module services:** Level 3. Each running module service mounts the shared `townlight_core.agent_ready` helpers and adds the discovery, operator policy, scoped delegated token, audit and human-only gate surface described below. The `docs/llms.txt` of this repository is a static suite overview. The public website publishes suite-level [robots.txt](https://townlight.org/robots.txt), [llms.txt](https://townlight.org/llms.txt) and the [Agent-Ready overview](https://townlight.org/agent-ready.html).

> **Where people control agents:** in the Windows app, use the **Agent Access** card in **Settings**. A separate module service has only the API routes (`/api/v1/agent/policy`, `/api/v1/agent/tokens`, `DELETE /api/v1/agent/tokens/{id}`, `/api/v1/agent/audit`), secured by that module's staff-key contract.

## Default Operator Policy (per module on unreleased `main`)

| Control | Default | Notes |
| :--- | :--- | :--- |
| Public live-agent read access (`ai-input`) | **ON** (`true`) | Fails closed to `false` on invalid configuration |
| AI model training crawlers (`ai-train`) | **OFF** (`false`) | Fails closed to `false` on invalid configuration |
| Delegated operator agents (Bearer + MCP) | **OFF** (`false`) | Fails closed to `false` on invalid configuration |
| Public/MCP rate limit (per client IP or token/min) | `60` (`1..=600`) | Falls back to `60` on invalid configuration |

Each module uses its own environment-variable prefix (for example `CIVICCOURT_*`, `CIVICHR_*`, `CIVICLEGAL_*`, `CIVICSAFETY_*`, `TOWNLIGHT_STATION_*`, `TOWNLIGHT_*`) and its own Agent Access sidecar path. See each module's `docs/AGENT-API.md` for the exact variable names, sidecar resolution order and staff-key header. Once a sidecar exists it wins over environment defaults; change policy through `PUT /api/v1/agent/policy`. A corrupt sidecar is quarantined and fails closed.

Behind a reverse proxy, start the module with uvicorn `--proxy-headers --forwarded-allow-ips=<gateway IP>` (never `*`) so per-client rate limits use the real client address; an untrusted proxy header is ignored and all visitors share one bucket.

## Runtime Discovery Endpoints (per module on unreleased `main`)

| Method & Path | Purpose |
| :--- | :--- |
| `GET /health` | JSON liveness probe; always available and exempt from the public-agents OFF switch and public rate limit |
| `GET /robots.txt` | Crawler rules with `Content-Signal: search=yes, ai-input=yes, ai-train=no` and `Allow` before `Disallow`; always available |
| `GET /llms.txt` | Plain-Markdown overview, public routes, operator controls and human-only gates (`403 public_agents_disabled` when off) |
| `GET /api/v1/public/openapi.json` | Filtered OpenAPI 3.1 schema containing only public GET routes, with security schemes and requirements stripped (`403` when off) |

## Public Routes

Each module's public read and compute routes follow its public-agent policy and shared per-client rate limit. The filtered public OpenAPI schema contains only the public GET routes; POST-only public helper routes are documented in each module's `docs/AGENT-API.md` and `/llms.txt`. Persisted workpapers, staff routes, operator controls and official publication routes are excluded from the public schema, the public routes list, the robots allow rules, the public OFF switch and the public rate limit.

Turning public agent access off (`public_agents_enabled=false`) returns HTTP `403` with `{"error":{"code":"public_agents_disabled",...}}` on shared public routes until it is turned back on; `/health` and `/robots.txt` remain available. Exceeding the public rate limit returns HTTP `429 Too Many Requests` with a `Retry-After` header and `{"error":{"code":"public_rate_limited",...}}`.

## Level 3 Delegated Agent Access (Operator-Controlled, Default Off)

1. An authenticated human operator enables delegated access with `PUT /api/v1/agent/policy` (`{"delegated_agents_enabled": true}`).
2. The operator mints a scoped token with `POST /api/v1/agent/tokens` (`{"name": "...", "scopes": ["read"]}`, optional `ttl_seconds`; the Windows app uses one scope for each part, such as `records:read`). The plaintext `tl_agent_<id>.<secret>` token is returned once; only its SHA-256 hash is persisted.
3. The agent calls `POST /api/v1/agent/mcp` with `Authorization: Bearer tl_agent_...` using JSON-RPC 2.0 (`initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`).

Every authenticated MCP call is recorded in the module's bounded persisted audit log (`GET /api/v1/agent/audit`) with `token_id`, `token_name`, `method`, `path_or_tool`, `outcome` and `status_code`. Revoking a token with `DELETE /api/v1/agent/tokens/{id}` immediately rejects further calls with `401 agent_token_revoked`.

QuorumRelay is a standalone connector engine with its own Starlette-native Agent-Ready surface; it is not mounted inside the Townlight desktop runtime. Station and QuorumRelay are not parts of the Windows app, so its agent endpoint does not reach them.

## Human-Only Gates

The following actions stay behind human sessions and are blocked for delegated `tl_agent_...` Bearer tokens with `403`:

- **Suite-level administration:** Windows release publication, code signing, installer composition and Windows profile administration are manual human operations; no delegated agent token is accepted on staff, operator or publication actions.
- **Agent Access administration (per module):** `/api/v1/agent/policy`, `/api/v1/agent/tokens`, `DELETE /api/v1/agent/tokens/{id}` and `/api/v1/agent/audit` require the module's human staff-key contract; agent tokens are blocked.
- **Module staff, operator, persisted-workpaper and publication routes:** each module's `docs/AGENT-API.md` lists the exact routes, which require a human staff key, write token or operator session; agent tokens are blocked.
- **API docs:** `/openapi.json`, `/docs`, `/redoc`, `/favicon.ico` and `/docs/oauth2-redirect` are blocked for delegated agent tokens.

Discovery/health paths (`/health`, `/robots.txt`, `/llms.txt`, `/api/v1/public/openapi.json`), public routes and the MCP endpoint `/api/v1/agent/mcp` remain reachable with an agent Bearer token.

## Module Repositories

| Product | Repository | Agent API guide | Static llms.txt |
| :--- | :--- | :--- | :--- |
| Townlight Core | [townlight/core](https://github.com/townlight/core) | [docs/AGENT-API.md](https://github.com/townlight/core/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/core/blob/main/docs/llms.txt) |
| Records | [townlight/sunshine](https://github.com/townlight/sunshine) | [docs/AGENT-API.md](https://github.com/townlight/sunshine/blob/master/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/sunshine/blob/master/docs/llms.txt) |
| Meetings | [townlight/meetings](https://github.com/townlight/meetings) | [docs/AGENT-API.md](https://github.com/townlight/meetings/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/meetings/blob/main/docs/llms.txt) |
| Code | [townlight/ordinances](https://github.com/townlight/ordinances) | [docs/AGENT-API.md](https://github.com/townlight/ordinances/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/ordinances/blob/main/docs/llms.txt) |
| Access | [townlight/access](https://github.com/townlight/access) | [docs/AGENT-API.md](https://github.com/townlight/access/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/access/blob/main/docs/llms.txt) |
| Notice | [townlight/notice](https://github.com/townlight/notice) | [docs/AGENT-API.md](https://github.com/townlight/notice/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/notice/blob/main/docs/llms.txt) |
| Zoning | [townlight/zone](https://github.com/townlight/zone) | [docs/AGENT-API.md](https://github.com/townlight/zone/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/zone/blob/main/docs/llms.txt) |
| Planning | [townlight/plan](https://github.com/townlight/plan) | [docs/AGENT-API.md](https://github.com/townlight/plan/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/plan/blob/main/docs/llms.txt) |
| Permitting | [townlight/permit](https://github.com/townlight/permit) | [docs/AGENT-API.md](https://github.com/townlight/permit/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/permit/blob/main/docs/llms.txt) |
| Inspections | [townlight/inspect](https://github.com/townlight/inspect) | [docs/AGENT-API.md](https://github.com/townlight/inspect/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/inspect/blob/main/docs/llms.txt) |
| Station | [townlight/station](https://github.com/townlight/station) | [docs/AGENT-API.md](https://github.com/townlight/station/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/station/blob/main/docs/llms.txt) |
| Boards & Commissions | [townlight/boards](https://github.com/townlight/boards) | [docs/AGENT-API.md](https://github.com/townlight/boards/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/boards/blob/main/docs/llms.txt) |
| Contracts | [townlight/contracts](https://github.com/townlight/contracts) | [docs/AGENT-API.md](https://github.com/townlight/contracts/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/contracts/blob/main/docs/llms.txt) |
| Procurement | [townlight/procure](https://github.com/townlight/procure) | [docs/AGENT-API.md](https://github.com/townlight/procure/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/procure/blob/main/docs/llms.txt) |
| Data | [townlight/data](https://github.com/townlight/data) | [docs/AGENT-API.md](https://github.com/townlight/data/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/data/blob/main/docs/llms.txt) |
| Budget | [townlight/budget](https://github.com/townlight/budget) | [docs/AGENT-API.md](https://github.com/townlight/budget/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/budget/blob/main/docs/llms.txt) |
| Grants | [townlight/grants](https://github.com/townlight/grants) | [docs/AGENT-API.md](https://github.com/townlight/grants/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/grants/blob/main/docs/llms.txt) |
| 311 | [townlight/311](https://github.com/townlight/311) | [docs/AGENT-API.md](https://github.com/townlight/311/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/311/blob/main/docs/llms.txt) |
| Communications | [townlight/comms](https://github.com/townlight/comms) | [docs/AGENT-API.md](https://github.com/townlight/comms/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/comms/blob/main/docs/llms.txt) |
| Parks | [townlight/parks](https://github.com/townlight/parks) | [docs/AGENT-API.md](https://github.com/townlight/parks/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/parks/blob/main/docs/llms.txt) |
| Utilities | [townlight/utility](https://github.com/townlight/utility) | [docs/AGENT-API.md](https://github.com/townlight/utility/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/utility/blob/main/docs/llms.txt) |
| Library | [townlight/library](https://github.com/townlight/library) | [docs/AGENT-API.md](https://github.com/townlight/library/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/library/blob/main/docs/llms.txt) |
| Elections | [townlight/elections](https://github.com/townlight/elections) | [docs/AGENT-API.md](https://github.com/townlight/elections/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/elections/blob/main/docs/llms.txt) |
| QuorumRelay (preview) | [townlight/quorumrelay](https://github.com/townlight/quorumrelay) | [docs/AGENT-API.md](https://github.com/townlight/quorumrelay/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/quorumrelay/blob/main/docs/llms.txt) |
| Courts (parked) | [townlight/court](https://github.com/townlight/court) | [docs/AGENT-API.md](https://github.com/townlight/court/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/court/blob/main/docs/llms.txt) |
| HR (parked) | [townlight/hr](https://github.com/townlight/hr) | [docs/AGENT-API.md](https://github.com/townlight/hr/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/hr/blob/main/docs/llms.txt) |
| Legal (parked) | [townlight/legal](https://github.com/townlight/legal) | [docs/AGENT-API.md](https://github.com/townlight/legal/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/legal/blob/main/docs/llms.txt) |
| Safety (unpublished candidate) | [townlight/safety](https://github.com/townlight/safety) | [docs/AGENT-API.md](https://github.com/townlight/safety/blob/main/docs/AGENT-API.md) | [docs/llms.txt](https://github.com/townlight/safety/blob/main/docs/llms.txt) |

## Verifying Locally

```bash
python <forkcommons-.github>/tools/forkcommons-agent-check/agent_check.py verify-manifest install-manifest.json
python -c "import json, jsonschema; jsonschema.validate(json.load(open('install-manifest.json', encoding='utf-8')), json.load(open('<forkcommons-.github>/schemas/install-manifest.v1.schema.json', encoding='utf-8')))"
```

The umbrella CI `agent-manifest` job runs both checks against the pinned ForkCommons checker and schema.
