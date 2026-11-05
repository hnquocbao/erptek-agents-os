# EAO-3 findings: Hermes Agent runtime spike (dev-box part)

Date: 2026-11-05. Code, tests and evidence: `spikes/hermes/` (start with its `README.md`).
Zalo plugin review: `spikes/hermes/zalo-plugin-review.md`. VPS plan: `spikes/hermes/runbook-vps.md`.

## Read this first: what this spike does and does not prove
There is no LLM key and no provider egress on the dev box, so every "model" turn came from a **deterministic stub**
(`spikes/hermes/stub_model/`, OpenAI-compatible, port 8700) that returns a scripted `tool_calls` response when the user text
matches a rule and then quotes the tool result. This proves the **plumbing** Hermes would rely on: config, profiles, MCP
discovery and dispatch, the API server and its auth, cron, secret scoping. It says **nothing** about whether a real model
chooses the right tool, answers in good Vietnamese, cites faithfully, resists prompt injection, or what it costs.

## Result per acceptance criterion
| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Pinned install in a venv outside the repo | **Pass** | Hermes `v0.22.7+236.gcb11094 (2026.9.24)`, SHA `cb11094936c89ba1831afe533de9b4aae05798bf` (236 commits after release tag `v0.22.7` = `b200f5bc...`; I pinned the SHA because the docs I read match it). `/home/user/src/hermes-agent` (git) + `/home/user/src/hermes-venv` (CPython **3.14.6** via uv, extras `mcp,messaging`). |
| 2 | Two profiles, own home/config/SOUL/.env; secret not visible across profiles; test | **Pass, with a serious caveat** | `evidence/isolation.txt`, `tests/test_profile_isolation.py`. Details below. |
| 3 | MCP tool call driven by model, citation in answer, transcript | **Pass** (via API server and cron; **not** via CLI one-shot) | `evidence/api-server-auth.txt`, `evidence/mcp-transcript-stublog.txt`, `evidence/api-runs-sse.txt` |
| 4 | API server, auth ok / refused, Paperclip needs | **Pass** | `evidence/api-server-auth.txt`; Paperclip needs below |
| 5 | Cron job running against the stub | **Pass** | `evidence/cron.txt`; 5+ runs recorded, `last_status: ok` |
| 6 | Zalo plugin static review | **Done: go-with-conditions** | `spikes/hermes/zalo-plugin-review.md` |
| 7 | README + VPS runbook | **Done** | `spikes/hermes/README.md`, `runbook-vps.md` (written from docs, not executed) |
| 8 | pytest for stub, MCP tool, isolation, API auth; mark live | **Pass** | 18 tests, 10 offline + 8 `live`; `pytest -q` in `spikes/hermes` |
| opt | `odoo-mcp` read-only through Hermes | **Pass** | `evidence/odoo-mcp-via-sales.txt`: `erptek-sales` called `search_records(product.product, limit 3)` and got 3 rows (odoo-mcp unmodified; it loads its own `.env`, so no Odoo key is in Hermes config) |

## What worked (with evidence)
- **Install**: `uv pip install -e '.[mcp,messaging]'` from the pinned checkout. Dependencies are exact-pinned in `pyproject.toml`.
- **Profiles**: `hermes profile create` gives each profile `config.yaml`, `SOUL.md`, `.env`, `cron/`, `sessions/`, `memories/`,
  `skills/`, `logs/` under `$HERMES_HOME/profiles/<name>`. `-p <name>` selects it. SOUL.md is injected as the system prompt (visible in the stub's request log).
- **MCP**: stdio server registered under `mcp_servers:` in the profile's `config.yaml`; Hermes lists it as `mcp__kb__kb_search`
  (+ resource/prompt helper tools). Request `Đại lý có được trả lại hàng chưa mở không?` to `POST :8642/v1/chat/completions` → stub issues
  `tool_calls mcp__kb__kb_search` → Hermes executes it → final answer contains
  `Nguồn / Source: LEG-02 · Hợp đồng đại lý v4 · §7.2`. Hermes wraps every tool result in an `<untrusted_tool_result>` block that tells the model to treat it as data: a useful built-in prompt-injection mitigation.
- **API server** (`API_SERVER_ENABLED=true`, `API_SERVER_KEY`, port 8642/8643): `/health` open (200); `/v1/chat/completions`,
  `/v1/runs`, `/v1/models` return **401** without a key and with a wrong key; **200** with `Authorization: Bearer <key>`.
  `/v1/capabilities` advertises `run_submission, run_events_sse, run_stop, run_steer, responses_api, runs_idempotency`. A `/v1/runs` run
  streamed `tool.started`, `tool.completed`, `message.delta` over SSE. `/v1/runs/{id}/stop` was **not** exercised.
- **Cron**: `hermes -p erptek-staff-brain cron create "every 1m" "Summarise new KB items"`; the profile's gateway ticks every 60 s,
  ran the job with the MCP tools available, wrote `cron/output/<job>/<ts>.md` containing the cited KB-INDEX answer. Observed cadence for "every 1m" was **about 2 minutes** (ticks land just before the due time), so do not rely on sub-2-minute precision.
- **Odoo MCP reuse**: the other lane's `odoo-mcp` (stdio, own venv, mcp<2) works unchanged beside our mcp 2.x demo server in one Hermes profile.

## Secret isolation: exactly what is and is not isolated
Positive: each profile has its own `.env`; the gateway for a profile loads only that file. From `erptek-sales`, the agent's
`terminal` tool printed `SALES_ONLY_TOKEN` (its own) and got `NOT_SET` for `STAFF_BRAIN_ONLY_TOKEN` (the other profile's). Files are 0600; neither profile's `config.yaml`/`SOUL.md` contains the other's secrets (tests).
Negative, and important:
1. **Not filesystem-isolated on one host/uid.** A sales-profile turn read the staff profile's `.env` with `base64 -w0 <path>`; plain `cat` came back with the values masked (Hermes output redaction), base64 did not. Test `test_known_limitation_same_host_file_read_is_not_blocked` pins this behaviour. Conclusion: ADR-0004's "own container per profile" is **necessary**, not optional.
2. The agent's tools **see all variables of their own profile `.env`** (a custom variable passed through; `API_SERVER_KEY` was stripped as a known gateway name). A prompt-injected agent can leak its own tokens. Keep each container's `.env` minimal.
3. A shell-exported provider key leaks in: Hermes prints "will inherit keys from your shell environment". The tests run Hermes with a scrubbed env; production must too.

## Paperclip `hermes_gateway` adapter: what it needs from Hermes
From `paperclip/doc/HERMES_GATEWAY_ONBOARDING.md`: a **running** Hermes API server per agent (the adapter never starts Hermes),
`API_SERVER_ENABLED=true` + `API_SERVER_KEY` (the same value goes into the join request as `agentDefaultsPayload.apiKey`),
`apiBaseUrl` reachable from the Paperclip server process (loopback HTTP ok; remote needs HTTPS), `paperclipApiUrl` (default :3100),
`sessionKeyStrategy: issue`, a provider key in Hermes, and a *separate* Paperclip agent key claimed after approval. It uses `/health`, `/v1/capabilities`, `/v1/runs`, SSE and stop; everything except stop was reproduced here. Start command: `API_SERVER_ENABLED=true hermes gateway run --replace --accept-hooks`.
One API port per profile means **one Paperclip agent per profile/container**. The paperclip lane's :3100 was not touched and Paperclip was not connected to Hermes in this spike.

## Surprises and gotchas (cost real time)
1. **Python 3.14 only**: dependencies are gated `python_version >= '3.14'`; the host has 3.13 so uv fetched 3.14.6.
2. **Minimum context 64K** is enforced even for `provider: custom` ("below the minimum 64,000 required"); the stub now advertises 131072.
3. **`hermes chat --oneshot` and `hermes -z` start MCP discovery in a background thread and do not wait**: the model saw no MCP tools. Gateway/API server and cron load them at start. Matters for scripted one-shots; use the API server.
4. `mcp` 2.x renamed `FastMCP` → `MCPServer`; third-party MCP servers pinned to `mcp<2` must keep their own venv (as `odoo-mcp` does).
5. Tool Search (progressive tool disclosure) is on by default; the spike sets `tools.tool_search.enabled: off`. With a real model the default `auto` path (`tool_search`/`tool_describe`/`tool_call`) is **untested**.
6. Every standalone gateway also ticks the `default` profile's cron (log: "will tick ['default', '<profile>']"); with two gateways on one host, default-profile jobs would fire twice. Fine in one-container-per-profile; keep `default` empty.
7. Starting two standalone gateways back-to-back: the second is refused ("a gateway already owns this host ... not published its served set yet") until the first is up. Also, a CLI one-shot **auto-starts a background gateway** that idles out after 600 s.
8. Extra background model calls per conversation (title generation; a "review and update the skill library" pass appeared in the stub log). With a real provider this multiplies calls and cost; find the off-switches (not done).
9. Unrequested outbound attempts: `hermes-agent.nousresearch.com` (model catalog, falls back to GitHub raw), `openrouter.ai`, `huggingface.co`. All blocked here without breaking anything; origin of the last one unknown.
10. Footprint: one idle gateway ~320-350 MB RSS plus ~75 MB per stdio MCP server (dev box, measured with `ps`). Two profiles ≈ 0.8 GB. Per-employee containers add up; role-level profiles (as ADR-0004 says) are the right start.

## Limits of this test (not proven)
Model quality and tool-choice; Vietnamese answer quality; citation faithfulness under a real model; injection resistance (only the built-in
wrapper was observed, never attacked); load, concurrency, long sessions, memory growth; the `/stop` and `/steer` endpoints; the Paperclip
↔ Hermes round trip; the containerised layout (no Docker here); Telegram and Zalo live; real egress behaviour; `hermes update` behaviour; skills/memory features.

## Still needs the VPS
Docker runtime per `runbook-vps.md`: digest-pinned image, read-only rootfs, per-profile volumes and uid; the egress allowlist and a packet capture to
confirm the real destination list; Telegram bot per profile; Zalo plugin pilot per its review conditions (token-in-URL logging check, allowlist, long-polling only); a real model
provider incl. cost per turn and the tool-search path; Paperclip adapter smoke test; backups; upgrade drill (digest bump with the `live` tests green).

## Risks
| Risk | Severity | Mitigation |
|---|---|---|
| Same-host profiles can read each other's files | High | Container + uid + volume per profile (already in ADR-0004); no shared mounts |
| Agent tools can read the profile's own secrets; redaction is bypassable | High | Minimal `.env` per container, egress allowlist, per-profile bot/provider keys, no secrets Odoo-side beyond a read-only key |
| Very fast release cadence and self-update (236 commits in about a week; canary tags) | Medium | Pin digest/SHA, disable self-update, upgrade drill with the live tests |
| Community Zalo plugin runs in-process with gateway secrets | Medium | SHA-pinned fork, own container holding only the Zalo token (review conditions) |
| Extra background model calls raise cost | Medium | Measure on the real provider; find the switches |
| Python 3.14-only, uv-managed; 64K context floor limits small local models | Low-Med | Use the official image; choose a provider with >= 64K |
| Hidden outbound calls (catalog, others) | Low | Default-deny egress; confirm by capture |

## Effort (rough, one engineer)
VPS container + egress + secrets for 2 profiles: 2 days. Telegram live per profile + allowlists: 1 day. Real model bring-up, tool-search path, cost measurement, Vietnamese eval against the KB bench: 2 to 3 days. Paperclip adapter smoke: 1 day (depends on the paperclip lane). Zalo pilot incl. verification checks and a vetted fork: 2 days. Upgrade drill + backups + monitoring: 1.5 days. About **10 to 11 days** to a supervised pilot, excluding PDPL review.

## Verdict on ADR-0004
**Supported with changes, not yet proven end to end:** the wiring ADR-0004 depends on (profile per role, MCP client, cron, Paperclip-compatible API server with key auth) works exactly as documented at the pinned SHA, and the spike makes "one container per profile" a hard requirement rather than a preference, so keep ADR-0004 at *Proposed* until the VPS pass shows a real model using the KB tool with citations, the egress allowlist holding, and a pinned Zalo fork passing its checks.
