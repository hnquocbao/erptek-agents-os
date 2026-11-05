# Paperclip pilot (EAO-2, dev-box part)

Runs Paperclip against an **external PostgreSQL** and exercises the control-plane features
ERPTEK would rely on, through the REST API, using deterministic fake agents (no LLM, no API keys).

| Item | Value |
|---|---|
| Package / version | `paperclipai@2026.1023.0` (npm `latest` dist-tag on 2026-11-05), pinned in `package.json` + `package-lock.json` |
| Server commit in build | `3d1afd5` (reported by `/api/health`; that is the git HEAD of *this* repo picked up at runtime, not a Paperclip SHA) |
| Install method | `npm install` of the published package (`node_modules/.bin/paperclipai`) |
| Node | **24.11+ required** (package `engines`); the box has Node 22, so Node `24.11.1` is installed as the npm package `node` into `node_modules/.bin/node` (pinned in `package.json`) |
| Database | `postgres://postgres:postgres@localhost:5432/paperclip` (main) and `.../paperclip_auth` (auth test). Embedded Postgres is NOT used (`config.json: database.mode = "postgres"`) |
| Ports | 3100 = main instance (`local_trusted`), 3101 = authenticated/private instance (auth test only) |

## Run it

```bash
cd spikes/paperclip
npm ci                      # ~2 min, ~3 GB node_modules (bundled agent CLIs: codex, copilot ...)
./run.sh start main         # first start onboards, pins config, starts on :3100
./run.sh start auth         # optional, :3101 authenticated/private, DB paperclip_auth
./run.sh status
export PATH=$PWD/node_modules/.bin:$PATH     # so `node` is 24.x for the scripts
node scenario.mjs           # criterion 2: feature scenario, re-runnable, exit code 0/1
node auth-check.mjs         # criterion 3: authenticated mode, non-member gets 403
./run.sh stop main|auth
```

`run.sh` starts Paperclip under `env -i`, so nothing from the caller's shell (API keys, proxy
settings, `ANTHROPIC_*`) reaches the server or the agent processes it spawns. Telemetry and update
checks are switched off in the generated config.

## Files

| Path | Purpose |
|---|---|
| `scenario.mjs` | Company, agents, goal/issue, delegation, atomic checkout, approval gates, budget, activity log. Writes `evidence/last-run.json`. |
| `agents/fake_agent.mjs`, `agents/lib.mjs` | The `process`-adapter fake agents (roles `controller`, `implementer`, `metered`; `FAKE_GRAB_ISSUE_ID` and `FAKE_HOLD` modes used by the checkout tests). They call the API back with the run JWT Paperclip injects. |
| `auth-check.mjs` | Authenticated-mode check against :3101. Writes `evidence/auth-check.json`. |
| `hermes-roundtrip.mjs`, `agents/hermes_callback.sh` | Paperclip <-> Hermes round trip (gateway + local), needs the Hermes lane services running. Writes `evidence/hermes-roundtrip.json`. |
| `run.sh` | Start/stop/status for both instances. |
| `evidence/` | Output of the last runs. |
| `runbook-vps.md` | Production deployment for the ops session. |
| `data/`, `data-auth/`, `var/` | Instance homes, logs. Git-ignored. Contain the dev master key and DB URL; never commit. |

## Re-runnability

The scenario reuses the company "ERPTEK Delivery" and the agents Controller and Implementer by
name and re-applies their adapter config. Each run creates a fresh goal, issues and a throw-away
"Metered <timestamp>" agent (terminated at the end), so repeated runs do not collide. The activity
check only looks at entries created since the run started.

## Reset

```bash
./run.sh stop main && ./run.sh stop auth
psql postgres://postgres:postgres@localhost/postgres -c 'drop database paperclip' -c 'create database paperclip'
rm -rf data data-auth var
```
