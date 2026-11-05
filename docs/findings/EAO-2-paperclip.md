# EAO-2 findings: Paperclip HQ pilot (dev-box part)

Date: 2026-11-05. Code, scripts and evidence: `spikes/paperclip/` (start with its `README.md`).
VPS/Tailscale/production plan: `spikes/paperclip/runbook-vps.md` (written from docs and code, not executed).

## Read this first: what this spike does and does not prove
No LLM key and no provider egress on the dev box, so every "agent" is a deterministic Node script run by Paperclip's `process`
adapter (`spikes/paperclip/agents/`). They call the REST API back with the short-lived run JWT Paperclip injects, exactly as a
real agent would. This proves the **control-plane mechanics** (identity, checkout, approvals, budgets, audit, auth). It says
nothing about Claude Code or Hermes behaving well under Paperclip's prompts, about real token accounting, or about running on
the VPS behind Tailscale. The ADR-0003 exit criterion (a Claude Code agent and a Hermes agent finishing tasks with approvals and
budgets on our VPS) is **not** met by this spike; it is the ops session's job.

## Result per acceptance criterion
| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Pinned version, `DATABASE_URL` to local Postgres | **Pass, with a Node caveat** | `paperclipai@2026.1023.0` from npm (`latest` tag), exact pin + lockfile. `config.json` has `database.mode: "postgres"`; 276 tables created in the local `paperclip` DB; no embedded Postgres started. Needs **Node >= 24.11**; box has 22, so Node 24.11.1 is installed from npm as the pinned package `node`. |
| 2 | Re-runnable API scenario | **Pass** | `scenario.mjs`: 16/16 checks, run twice in a row from a freshly restarted server (exit 0 both times), no manual steps. Output in `evidence/last-run.json`. |
| 2a | Company, reporting line, process adapter | Pass | "ERPTEK Delivery" (prefix ERP); Controller (role `ceo`) and Implementer (`engineer`, `reportsTo` Controller); `GET /org` returns the tree. |
| 2b | Goal, issue, wake, checkout, comment, in_review | Pass (one deviation) | Assigning an issue wakes the assignee (no manual heartbeat needed). Controller delegated a child issue; Implementer checked out (HTTP 200), commented (201), moved to `in_review`. Deviation: see "Surprises". |
| 2c | Atomic checkout | **Pass** | See evidence below. |
| 2d | Approval gate | **Pass** (two gates) | See below. |
| 2e | Budget | **Pass, with a caveat** | See below. |
| 2f | Activity log | Pass | 14 distinct action types asserted per run (see below). |
| 3 | Authenticated mode, non-member 403, Tailscale steps | **Pass locally; Tailscale untested** | `auth-check.mjs`: 12/12. Steps in `runbook-vps.md` section 5. |
| 4 | Hermes adapters: required config; try `hermes_local` | **Done; both adapters round-trip** | Config list below. First pass had no `hermes` CLI; the follow-up (section "Hermes round trip") ran both `hermes_gateway` and `hermes_local` end to end against the Hermes lane's stub. |

## What worked (with evidence, trimmed)

**Atomic checkout.** The Implementer checks out an issue and keeps it (`in_progress`); a second agent (Controller) tries:
```
POST /api/issues/{id}/checkout   (Controller run JWT)
-> 409 {"error":"Issue checkout conflict","details":{"status":"in_progress","assigneeAgentId":"<Implementer>","checkoutRunId":null,"executionRunId":null}}
```
Race: two agents, same unassigned issue, invoked at the same moment: results `Controller=409 / Implementer=200` in one run and
`200 / 409` in another. Exactly one winner in every run (5+ runs). Checkout also needs a real heartbeat run id
(`X-Paperclip-Run-Id`); a made-up id returns 500, so a board user or a bare agent API key cannot drive it outside a run.

**Approval gates.**
1. *Execution policy, approval stage* (per issue, participant = board user). The Implementer asked for `done`; the runtime intercepted it:
   `status: in_review`, `executionState: {status: pending, currentStageType: approval, currentParticipant: {type: user, userId: local-board}}`.
   Board `PATCH {status: done, comment}` -> HTTP 200, `status: done`, `executionState.status: completed`. The decision is stored in `issue_execution_decisions`.
2. *Hire approval* (`requireBoardApprovalForNewAgents: true`): `POST /agent-hires` creates agent `status: pending_approval` plus a pending
   `hire_agent` approval; `POST /agents/{id}/heartbeat/invoke` returns `409 "Agent is not invokable in its current state"`.
   `POST /approvals/{id}/approve` -> HTTP 200, agent `status: idle`.

**Budget.** Policy `scopeType: agent, amount: 5 (cents/month), hardStopEnabled: true`; each fake run posts a 3-cent cost event:
```
run 1: spent 3c, status idle
run 2: spent 6c, status paused, pauseReason "budget"       (activity: budget.hard_threshold_crossed)
run 3: POST /agents/{id}/heartbeat/invoke -> 409 "Agent is paused because its budget hard-stop was reached."
```
Hard stop works as documented (pause at >= 100%, refusal after). Cost events can be posted by the agent itself
(`POST /companies/{id}/cost-events`, needs `occurredAt`), so non-LLM agents can meter themselves.

**Activity log.** `GET /companies/{id}/activity` showed, per run (~90 entries), among others: `company.updated`, `agent.updated`,
`agent.hire_created`, `goal.created`, `issue.created`, `issue.checked_out`, `issue.comment_added`, `issue.updated`, `heartbeat.invoked`,
`approval.created`, `approval.approved`, `cost.reported`, `budget.policy_upserted`, `budget.hard_threshold_crossed`, plus environment lease and recovery events. Each entry has actor type/id, agent id, run id, entity and details.

**Authenticated mode (second instance, :3101, own DB `paperclip_auth`).** Bootstrap via `paperclipai auth bootstrap-ceo` (one-time invite, accepted by the first user), then:
| Caller | Request | Result |
|---|---|---|
| member (admin) | `GET /api/companies/{id}` | 200 |
| non-member (self-registered) | `GET` company / agents / issues / activity / costs | **403** `"User does not have access to this company"` |
| non-member | `GET /api/companies?scope=accessible` | `[]` |
| non-member | `POST /issues` | 403 |
| no cookie | `GET /api/companies/{id}` | 401 |

Note anyone who can reach the port can self-register until `PAPERCLIP_AUTH_DISABLE_SIGN_UP=true`; they get nothing, but it is still an account.

**Operations basics.** `paperclipai db:backup` works against the external Postgres (650 KB gz for the spike DB, needs `pg_dump`); automatic hourly backups are on by default and `/api/health` reports their age. `paperclipai doctor` passes. Install: ~2 min, **3.1 GB** `node_modules`. Server RSS 0.7 to 1.0 GB per instance.

## Hermes adapters: exact config needed (code read: `@paperclipai/hermes-paperclip-adapter@2026.1023.0`, `doc/HERMES_GATEWAY_ONBOARDING.md`)
Both are built in; no adapter-manager install needed.

`hermes_local` (Paperclip spawns `hermes chat -q <prompt> ... --source tool --yolo` on the Paperclip host, same OS user):
- the `hermes` binary on the server's PATH (or `adapterConfig.hermesCommand` / `command`); `HERMES_HOME`/profile via `adapterConfig.env`;
- provider key(s) in the Hermes config or in `adapterConfig.env` (`OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, ...);
- optional: `model` (default `auto` = whatever `~/.hermes/config.yaml` says), `provider`, `toolsets`, `maxTurnsPerRun`, `persistSession` (default true, resumes with `--resume`), `timeoutSec` (1800), `graceSec`, `extraArgs`, `instructionsFilePath`, `paperclipApiUrl`, `cwd`;
- no inbound URL or callback: Hermes talks back to Paperclip with the injected `PAPERCLIP_API_URL` / `PAPERCLIP_API_KEY` (run JWT) in its environment.
- Note `--yolo` is always passed (no approval prompts): Hermes runs unattended with its own command-approval layer off.

`hermes_gateway` (Paperclip calls an already-running Hermes API server; it never starts Hermes):
- `apiBaseUrl` (Hermes API server, default port 8642) and `apiKey` (= Hermes `API_SERVER_KEY`; Paperclip stores it as a `secret_ref` automatically, verified);
- Hermes started with `API_SERVER_ENABLED=true hermes gateway run --accept-hooks` and a provider key of its own;
- plain HTTP only to loopback; non-loopback needs HTTPS or `dangerouslyAllowInsecureRemoteHttp: true`;
- optional: `sessionKeyStrategy` (`issue` default, `agent`, `run`, `none`; sent as `X-Hermes-Session-Key`), `timeoutSec`, `eventReconnectMs`, `pollIntervalMs`, `headers`, `payloadTemplate`, `instructions`, `paperclipApiUrl` (a Paperclip URL **reachable from the Hermes host**, used so Hermes can call back);
- calls `POST /v1/runs`, then `GET /v1/runs/{id}` and the SSE `/v1/runs/{id}/events`, `.../stop` on cancel;
- two separate keys: Hermes `API_SERVER_KEY` (Paperclip -> Hermes) vs the Paperclip agent key claimed after the board approves the join request (Hermes -> Paperclip, `paperclipai join claim-key`). Do not reuse one for the other.

Tried on this box:
- `hermes_local` (first pass, before the Hermes CLI was available): `POST /companies/{id}/adapters/hermes_local/test-environment` -> `{"status":"fail","checks":[{"code":"hermes_cli_not_found","message":"Hermes CLI \"hermes\" not found in PATH"}]}`. The agent created fine but stays `paused` / lifecycle `verifying` ("The lifecycle step failed. Retry the operation.") and its heartbeat run stays `queued`. So a missing CLI blocks the agent rather than failing a run. Not re-tried with Hermes installed: `hermes` was never on PATH (the Hermes lane installs into a venv under `/home/user/src`).
- `hermes_gateway`: pointed at `http://127.0.0.1:8642` with a dummy key. Something answered on 8642 (the Hermes lane's gateway) and the run failed cleanly: `hermes_gateway_auth_failed`, "Hermes gateway HTTP 401. Check adapterConfig.apiKey matches the Hermes API_SERVER_KEY". That proves reachability and error reporting only; one request with a dummy key, no real key tried.

## Hermes round trip (follow-up, `hermes-roundtrip.mjs`, 10/10 checks, run 5 times, last 4 green)
Setup: Hermes lane's profile `erptek-staff-brain` (API server :8642, stub model :8700, MCP `kb_search`), Paperclip on :3100.
The Hermes API key is read from the profile `.env` by the script; it appears in no log or evidence file (`redact()` plus a grep of `evidence/` returned 0 hits).

**1. `hermes_gateway` ("Staff brain", company ERPTEK Delivery).** `apiBaseUrl=http://127.0.0.1:8642`, `apiKey=<Hermes key>`, `paperclipApiUrl=http://127.0.0.1:3100`.
- Paperclip stored the key as a `secret_ref` (the agent record never shows the value).
- Issue "Answer: Can distributors return unopened stock?" assigned -> Paperclip woke the agent on assignment, `POST /v1/runs` on Hermes, streamed SSE events:
  `tool.started mcp__kb__kb_search` -> `tool.completed` -> `message.delta` -> `run.completed`. Run status `succeeded`.
- Answer text and citation `LEG-02 · Hợp đồng đại lý v4 · §7.2` came back in the run output, and Paperclip itself posted that output as a comment authored by the agent (so even a model that never calls back still lands its answer in the issue; sometimes the comment appears a few seconds after the run ends).
- **Callback with Hermes' own Paperclip key.** The adapter does not pass the run JWT to Hermes: the wake prompt carries agent id, company id, run id and the API URL, no key. Hermes needs its own agent key (here `POST /agents/{id}/keys`, kept in a 0600 file; the production path is `join` + `claim-key`). A second issue made Hermes' `terminal` tool run `agents/hermes_callback.sh`, which posted a comment with that key:
  `Hermes callback answer: Có. Đại lý được trả lại hàng chưa mở trong 30 ngày ... Source: LEG-02 · Hợp đồng đại lý v4 · §7.2`, authored by Staff brain, delivered to `http://127.0.0.1:3100`.
  Two honest limits: the stub model cannot write a curl itself, so the issue title (`PROBE_CMD ...`) told it to run the script; and the first attempt returned **403 `cross_issue_influence_run_context_required`** because agent writes must carry `X-Paperclip-Run-Id`. The prompt does provide the run id, a real model must be told to send it, the script looks up its own running run instead.
- Activity log: for Staff brain, `issue.comment_added`, `cost.reported`, `environment.lease_acquired/released` entries per run (counts in `evidence/hermes-roundtrip.json`).
- Side effect to know: if the agent leaves the issue open, Paperclip schedules continuation runs (`scheduled_retry`, liveness `needs_followup`/`blocked`) and re-wakes Hermes, producing duplicate comments. A real Hermes prompt must end the issue (status/comment) or this loops until the retry cap. The script cancels its issues.

**2. `hermes_local`.** Putting the CLI on `adapterConfig.env.PATH` is **not enough**: the environment test runs `hermes --version` with the *server's* PATH (still `hermes_cli_not_found`). Working config: absolute `hermesCommand`, `env.HERMES_HOME=<profile home>` (selects the profile and its stub model), `model` = the profile's model (`erptek-stub-1`, `provider: auto`; `model: auto` makes the test warn `hermes_provider_unknown`), and some provider key variable in `env` (a placeholder `OPENAI_API_KEY` for the stub; without it the test warns `hermes_no_api_keys`). Why this matters: Paperclip only marks an agent ready if the environment test is a clean `pass` (a `warn` leaves it `paused`/`verifying`; `POST /agents/{id}/lifecycle/retry` re-runs it).
Result: agent `ready`, the issue woke it, Paperclip spawned `hermes chat -q ... --source tool --yolo`, Hermes called `kb_search` (unlike `--oneshot`, `chat -q` does load MCP here) and the output contained the `LEG-02` citation; run `succeeded`.

**3. Cost and budget.** Hermes reports **no usage** through either adapter: run `usageJson` is `{costStatus: "unpriced", costUsd: null, inputTokens: 0, provider: "hermes_gateway"}`, so `cost.reported` events carry 0 cents (74 events, 0 cents in total). Consequences, shown by the script on the Staff brain agent:
- budget policy `amount: 100c`, `unpricedUsagePolicy: "block"` (the default) -> `POST /heartbeat/invoke` returns `409 "Agent cannot start work because recorded usage has no reliable price."`; the agent is effectively frozen by its own budget as soon as it has any unpriced run.
- same budget with `unpricedUsagePolicy: "allow"` (`POST /companies/{id}/budgets/policies`) -> `202`, runs again. The budget is then *not enforceable* for Hermes: spend stays 0.
- To get a real cap, spend must be reported: from the Hermes side (a hook or the agent posting `POST /cost-events` with its own key), or imported from the provider (`/accounting/provider-costs/import`), or enforced where the money is spent (provider-side key limits, an LLM proxy). With the stub there is nothing to price, so this was not exercised with real tokens. The budget policy occasionally needed a few seconds before `allow` took effect after `block` (1 in 6 runs got a 409 first; the script retries).

## What didn't work / surprises
1. **Node 24 requirement.** Package `engines` says `>=24.11`; the CLI warns and every `@paperclipai/*` dependency repeats it. Node 22 only worked because I ran under 24. The VPS needs Node 24 and the upgrade path must track it.
2. **Agents cannot set `in_review` on their own.** The server rejects an agent-authored `in_review` without a "real review path" (HTTP 422 `invalid_issue_disposition`): a human `assigneeUserId`, a pending approval, an interaction, an execution policy, or a monitor. The scenario hands the issue to the board user in the same PATCH. Good governance, but it means every Claude Code/Hermes prompt must know this, and the docs' simple lifecycle diagram is misleading.
3. **Budgets vs the `process` adapter.** Setting `budgetMonthlyCents` on an agent whose runs record *unpriced* usage (any adapter that does not report tokens/cost, such as `process`) makes the very next invocation fail: `409 "Agent cannot start work because recorded usage has no reliable price."` (default `unpricedUsagePolicy: "block"`). Fix: `POST /budgets/policies` with `unpricedUsagePolicy: "allow"`, then report cost events yourself. Real budgets for Claude Code are only as good as what the adapter parses from the CLI. This is the main thing to verify on the VPS.
4. **Cost events are self-reported for fake/non-LLM agents**; nothing stops an agent from under-reporting. It is accounting, not enforcement at the provider.
5. **Repair wakes.** An agent that leaves an issue `in_progress` gets "disposition repair" wake-ups and, eventually, an escalation (`issue.disposition_repair_scheduled/escalated`). Fine for real agents, noisy for tests; the scenario cancels its leftover issues.
6. **Docs drift.** The reference clone (a newer commit than the published package) documents things the 2026.1023.0 package lacks or names differently. Everything above was checked against the installed package, not the docs. Release cadence is high (nightly/canary every day or two).
7. `/api/health` in `local_trusted` reports the git state of the *working directory* the server was started in (it showed this repo's HEAD). Cosmetic, but do not read it as Paperclip's commit; use `version`.
8. The first start of `paperclipai onboard --yes` launches the server in the foreground; `run.sh` works around it. `paperclipai run` refuses to start without an existing config in a non-interactive shell.

## Gaps and risks (all confirmed unless marked)
- **Secrets are readable by agents, and the server's environment leaks to them.** A `process` agent run printed (names only) `DATABASE_URL`, `ANTHROPIC_BASE_URL` and the other inherited server variables, ran as the same OS user as the server, and could `cat` `secrets/master.key` (44 bytes). Anything the service user can read, every agent can read, including the DB password and the key that decrypts all company secrets. `run.sh` mitigates the env part (`env -i`), not the file or DB access. Production needs a separate low-privilege OS user or container for agent execution, or an adapter that sandboxes (Paperclip has sandbox/remote runner options; **not tested**).
- **No SSO.** Better Auth with email + password only; no OIDC/SAML found in the auth module. Mitigation: Tailscale identity/ACLs in front, sign-up disabled, small user set.
- **Tenant isolation is by application checks, not by process.** Company scoping returned 403 correctly, but all companies share one DB and one OS user. ADR-0003's rule (one instance per client) is right; do not put clients in one instance.
- **Upgrade risk.** Rapid releases, forward-only migrations, behaviour changes between builds (see 6). Needs the staging rehearsal in the ADR.
- **Weight.** 3.1 GB of dependencies (bundled agent CLIs), ~1 GB RAM per instance.
- **Telemetry** defaults to on and the config has an `updates` check; both are off in our config. Verify on the VPS that no egress occurs.
- **Untested:** Claude Code (`claude_local`) agents, Tailscale, systemd, Docker, real adapters (Claude Code, Hermes), routines, the MCP gateway/governance doc, plugins, importing companies, S3 storage, public mode, concurrency beyond two agents, behaviour under a real model.

## Effort
Dev-box spike: about one working day including reading (install 2 min; scenario debugging was most of it, mainly the `in_review` rule, run ids and cost-event fields). Estimate for the rest of ADR-0003's exit criterion: ops session 1 to 2 days for VPS + Postgres + systemd + Tailscale + backups; 1 to 2 days to wire a real `claude_local` agent and a `hermes_*` agent with budgets and approvals; 1 day for a staging rehearsal of an upgrade. Roughly 4 to 5 days, inside the one-week criterion if nothing in "untested" bites.

## Verdict on ADR-0003
**Go, conditionally (strengthened): the round trip works on the dev box in both directions (Paperclip wakes Hermes via `hermes_gateway` and `hermes_local`, Hermes calls `kb_search`, the cited answer lands in the issue, and Hermes can call back with its own key), and atomic checkout, approval gates, hard budgets, audit log and per-company authorization all behave as advertised; but ADR-0003 should stay "Proposed" until a real Claude Code agent and a real model run on the VPS, because (a) Hermes usage is unpriced so its budgets cannot cap spend without extra cost reporting, (b) the agent-reads-secrets/DB-credentials and no-SSO gaps need OS-level separation and Tailscale ACLs, and (c) everything here used a deterministic stub, with no Claude Code agent tested at all.**
