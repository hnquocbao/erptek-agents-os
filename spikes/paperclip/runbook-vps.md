# Runbook: Paperclip on the VPS (for the ops session)

Target: Paperclip `authenticated` + `private` reachable only over Tailscale, external PostgreSQL,
managed by systemd. Written from the dev-box spike (version `paperclipai@2026.1023.0`). Items
marked **[untested]** could not be exercised on the dev box (no Tailscale, no systemd, no Docker).

## 0. Decisions to confirm first

1. **Node 24.11+** on the VPS (Paperclip refuses older). Install via NodeSource/nvm/`fnm`, not the distro package. Keep it pinned like Paperclip.
2. **Run as a dedicated unprivileged user** (`paperclip`), not root. Agents spawned by the `process` and `*_local` adapters run as the same OS user and inherit the server environment (see findings): everything that user can read, agents can read.
3. **No SSO.** Human login is Better Auth email + password only. Use `PAPERCLIP_AUTH_DISABLE_SIGN_UP=true` after the first admin exists and rely on Tailscale ACLs for network-level identity.
4. Docker is an option (`doc/DOCKER.md`, `docker/` in the Paperclip repo) but was not tested; this runbook uses npm + systemd.

## 1. Host preparation

```bash
useradd --system --create-home --shell /usr/sbin/nologin paperclip
install -d -o paperclip -g paperclip -m 750 /opt/paperclip /var/lib/paperclip /var/backups/paperclip
# Node 24.11+ (example with the npm "node" package, keeps it pinned beside Paperclip)
sudo -u paperclip bash -c 'cd /opt/paperclip && cp <repo>/spikes/paperclip/{package.json,package-lock.json} . && npm ci --omit=dev'
/opt/paperclip/node_modules/.bin/node -v   # must be >= 24.11
```

Use the committed `package.json`/`package-lock.json` so the version is exactly `2026.1023.0`
until the upgrade procedure (section 8) is run on purpose. If the system already has Node 24,
drop the `node` dependency from `package.json`.

## 2. PostgreSQL (external)

PostgreSQL 16 (what the spike used) on the VPS or a managed instance.

```sql
CREATE ROLE paperclip LOGIN PASSWORD '<generated>';
CREATE DATABASE paperclip OWNER paperclip ENCODING 'UTF8';
```

- Paperclip runs its own migrations on startup, so the role needs DDL rights on its database (owner is fine). It created 276 tables on the spike.
- Connection string: `DATABASE_URL=postgres://paperclip:<pw>@127.0.0.1:5432/paperclip`.
- `pg_hba.conf`: allow only `127.0.0.1`/the tailnet address. Never expose 5432 publicly.
- If a transaction-mode pooler (pgbouncer, Supabase pooler) sits in front, set `DATABASE_PREPARED_STATEMENTS=false` and give migrations a direct URL via `DATABASE_MIGRATION_URL`.
- Pool tuning (optional): `DATABASE_POOL_MAX` (default 10).

## 3. Secrets and the master key

Paperclip encrypts company secrets (including adapter API keys it converts to `secret_ref`) with a
local 32-byte master key. Default location: `$PAPERCLIP_HOME/instances/default/secrets/master.key`
(generated on first start). A second key, `decision-signing.key`, sits beside it.

- **Losing the master key makes every stored secret unrecoverable.** Back it up separately from the DB dump (different location, different access). A DB backup without the key is useless for secrets; a key without the DB is useless.
- Prefer supplying it explicitly: `PAPERCLIP_SECRETS_MASTER_KEY_FILE=/etc/paperclip/master.key` (root-owned, mode 0400, readable by the service via `LoadCredential=` below) or `PAPERCLIP_SECRETS_MASTER_KEY` (base64/hex/raw 32 bytes). Generate once: `openssl rand -base64 32`.
- `PAPERCLIP_SECRETS_STRICT_MODE=true` forces sensitive env vars to be secret refs rather than plaintext in adapter config.
- Also set a stable `BETTER_AUTH_SECRET` (random, 32+ bytes). Sessions break if it changes.
- Remember: any secret bound to an agent is readable by that agent, and the `process`/`*_local` adapters also inherit the *server's* environment (including `DATABASE_URL`) and can read `master.key` if the OS user can. Keep the service environment minimal and consider a separate OS user or container for agent execution.

Environment file `/etc/paperclip/paperclip.env` (root:paperclip 0640):

```ini
DATABASE_URL=postgres://paperclip:CHANGE_ME@127.0.0.1:5432/paperclip
BETTER_AUTH_SECRET=CHANGE_ME_32+_random_bytes
PAPERCLIP_HOME=/var/lib/paperclip
PAPERCLIP_DEPLOYMENT_MODE=authenticated
PAPERCLIP_DEPLOYMENT_EXPOSURE=private
PAPERCLIP_BIND=tailnet
PORT=3100
PAPERCLIP_SECRETS_MASTER_KEY_FILE=/etc/paperclip/master.key
PAPERCLIP_SECRETS_STRICT_MODE=true
PAPERCLIP_AUTH_DISABLE_SIGN_UP=true       # set AFTER the first admin has signed up (section 5)
PAPERCLIP_TELEMETRY_DISABLED=1
DO_NOT_TRACK=1
# PAPERCLIP_ALLOWED_HOSTNAMES=paperclip.<tailnet>.ts.net   (comma-separated, for the MagicDNS name)
```

## 4. systemd unit

The CLI can install its own service (`paperclipai service install`), but it needs a systemd *user*
manager; use a system unit instead. **[untested on this box: no systemd]**

`/etc/systemd/system/paperclip.service`:

```ini
[Unit]
Description=Paperclip control plane
After=network-online.target postgresql.service tailscaled.service
Wants=network-online.target

[Service]
User=paperclip
Group=paperclip
WorkingDirectory=/opt/paperclip
EnvironmentFile=/etc/paperclip/paperclip.env
Environment=PATH=/opt/paperclip/node_modules/.bin:/usr/local/bin:/usr/bin:/bin
ExecStart=/opt/paperclip/node_modules/.bin/paperclipai run -d /var/lib/paperclip
Restart=on-failure
RestartSec=5
# hardening (agents inherit these limits)
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/paperclip /var/backups/paperclip
PrivateTmp=true
ProtectHome=true
# keep the master key out of the service's reach unless it is needed at runtime
# LoadCredential=master.key:/etc/paperclip/master.key   (then PAPERCLIP_SECRETS_MASTER_KEY_FILE=%d/master.key)

[Install]
WantedBy=multi-user.target
```

First start needs a config file: run once as the service user
`PAPERCLIP_HOME=/var/lib/paperclip paperclipai onboard --yes --bind tailnet -d /var/lib/paperclip`
(it also starts the server in the foreground; stop it with Ctrl-C once `/api/health` answers),
then `systemctl enable --now paperclip`. After onboarding edit
`/var/lib/paperclip/instances/default/config.json`: `telemetry.enabled=false`,
`updates.checkEnabled=false`, `database.mode="postgres"` with the connection string (or rely on
the `DATABASE_URL` env, which overrides it). The spike's `run.sh` shows the same steps.

If `paperclipai run` ever prompts, it is because the config is missing; it never prompts once
`config.json` exists (the dev box confirmed `run` exits with "No config found and terminal is
non-interactive" otherwise).

## 5. Tailscale, authenticated + private

1. Install Tailscale on the VPS, `tailscale up --ssh=false`, give the node a tag (e.g. `tag:paperclip`) and write an ACL that lets only the ERPTEK admin group reach `tag:paperclip:3100`. **[untested]**
2. **[untested]** `PAPERCLIP_BIND=tailnet` makes Paperclip listen on the detected Tailscale IP only (alternative: `loopback` + `tailscale serve --bg --https=443 http://127.0.0.1:3100` for HTTPS on `https://<node>.<tailnet>.ts.net`; the HTTPS variant is the better choice because session cookies then travel over TLS).
3. Allow the MagicDNS hostname: `PAPERCLIP_ALLOWED_HOSTNAMES=<node>.<tailnet>.ts.net` or `paperclipai allowed-hostname <host> -d /var/lib/paperclip`.
4. Create the first admin: with the service running in `authenticated` mode, `sudo -u paperclip env $(cat /etc/paperclip/paperclip.env | xargs) paperclipai auth bootstrap-ceo -d /var/lib/paperclip --base-url https://<node>.<tailnet>.ts.net` prints a one-time invite URL (valid ~72 h). Open it from a tailnet device, sign up, accept. (On the dev box this flow was driven end to end through the API in `auth-check.mjs`; the CLI needs the same `authenticated` mode in `config.json`, otherwise it says "Bootstrap CEO invite is only required for authenticated mode".)
5. Set `PAPERCLIP_AUTH_DISABLE_SIGN_UP=true` and restart. Without it anybody on the tailnet can self-register an account (they would still get 403 on every company they are not a member of; verified by `auth-check.mjs`).
6. Add the other humans through company invites (`paperclipai invite create ...` or the UI), not sign-up.
7. Do not use `authenticated`+`public` (needs a public URL, rate limiting and hardening) unless the requirement changes.

## 6. Backups

- Paperclip writes its own hourly `.sql.gz` backups (config `database.backup`: 60 min, 30 days retention) to `$PAPERCLIP_HOME/instances/default/data/backups`, and `/api/health` reports `databaseBackup.status` (warning if older than 26 h). One-off: `paperclipai db:backup -d /var/lib/paperclip --json` (needs `pg_dump` on PATH; verified on the dev box, 650 KB for the spike DB).
- Add a nightly `pg_dump -Fc` from cron/systemd timer as a second line, and copy both off the box (restic/borg to object storage).
- Back up **separately**: the master key, `BETTER_AUTH_SECRET`, `$PAPERCLIP_HOME/instances/default/data/storage` (attachments, local-disk provider), and the agent `workspaces/` and `companies/` directories (agent instruction bundles).
- Restore drill (do it once before go-live): stop service, `createdb`, `pg_restore`/`gunzip | psql`, restore master key and storage dir, start, check `/api/health`.

## 7. Operations

- Health: `curl http://<bind>:3100/api/health` (full details are hidden from unauthenticated callers in authenticated mode); `paperclipai doctor -d /var/lib/paperclip`.
- Logs: `journalctl -u paperclip`, plus files in `$PAPERCLIP_HOME/instances/default/logs` and per-run logs via `GET /api/heartbeat-runs/:id/log`.
- Resources seen on the dev box: about 0.7 to 1.0 GB RSS per server process, 3.1 GB of `node_modules`, 4 CPU / 15 GB was ample. Size the VPS at 2 vCPU / 4 GB minimum plus agent workloads.
- Agents: use the `process`, `http` or `hermes_*` adapters. Real adapters need their own provider keys supplied as company secrets, never in the unit file.

## 8. Upgrade procedure

1. Read the release notes for the target version; the project ships frequent canary/nightly builds, so pin a **stable** tag (`npm view paperclipai dist-tags`). Do not follow `latest` automatically.
2. Announce a window (no agent runs in flight: pause agents or wait for `GET /api/companies/:id/live-runs` to be empty).
3. Backup: `paperclipai db:backup`, plus `pg_dump -Fc`, plus a copy of the master key.
4. `cd /opt/paperclip && sudo -u paperclip npm install --save-exact paperclipai@<new>` (commit the changed lockfile to the repo).
5. `systemctl restart paperclip`; migrations run on startup. Watch `journalctl -u paperclip -f` and `/api/health` (`version`).
6. Smoke test: run `scenario.mjs`-style checks against a staging instance first (copy of the prod DB restored into a scratch database, port 3101), then in prod create a throw-away issue and confirm a heartbeat completes.
7. Rollback: stop, `npm install --save-exact paperclipai@<old>`, restore the pre-upgrade DB dump (migrations are forward-only; do not run an older server against a migrated DB).

## 9. Hardening checklist

- [ ] Dedicated OS user, systemd sandboxing, no root
- [ ] `authenticated` + `private`, bound to tailnet or loopback behind `tailscale serve`
- [ ] Sign-up disabled after first admin; Tailscale ACL restricts who reaches the port
- [ ] Master key, `BETTER_AUTH_SECRET` and DB password in root-owned files, not in the repo
- [ ] Telemetry and update checks off
- [ ] Nightly off-box backups plus tested restore
- [ ] Budget policies on every agent that talks to a paid API (see findings: set `unpricedUsagePolicy` deliberately)
- [ ] `requireBoardApprovalForNewAgents=true` on production companies
