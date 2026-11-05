# Runbook: Hermes on the VPS, one container per profile (for the ops session)

Status: **written from docs and dev-box findings, not executed** (no Docker daemon, no real tokens or model here).
Everything marked VERIFY must be checked on the VPS and the result written back to `docs/findings/EAO-3-hermes.md`.

## Why one container per profile
Dev-box finding: profiles isolate *environment* (a secret in one `.env` is invisible to the other profile's agent and
tools) but **not the filesystem**. Under one OS user, the other profile's agent can read `profiles/<other>/.env` with
`base64` (plain `cat` is output-redacted, trivially bypassed). So the boundary must be the container: each profile gets its
own container, its own volume, its own uid, and mounts nothing from the others. Never mount a shared `~/.hermes`.

## Layout (per profile `P` in {staff-brain, sales})
```
/srv/erptek/hermes/P/data   ->  /opt/data   (HERMES_HOME of the container; holds .env, config.yaml, SOUL.md, state.db, cron/, sessions/)
/srv/erptek/hermes/P/secrets/.env   root:root 0600, mounted read-only into /opt/data/.env (or delivered via docker secrets)
```
Image: the official `nousresearch/hermes-agent`, **pinned by digest** (`image: nousresearch/hermes-agent@sha256:...`),
chosen to match the tested version (v0.22.7+236 = `cb11094`; or the matching `X.Y.Z` image). Never `latest`/`stable`.
Record the digest next to the SHA in this file after the first pull.

```yaml
# compose.yaml (sketch; one stack per profile, own project name, own network)
services:
  hermes-staff-brain:
    image: nousresearch/hermes-agent@sha256:<DIGEST>
    command: gateway run                # s6-supervised inside the image
    restart: unless-stopped
    user: "10001:10001"                 # VERIFY the image's UID/GID remap options (HERMES UID/GID envs in docker.md)
    read_only: true                     # VERIFY: needs tmpfs for /tmp and writable /opt/data only
    tmpfs: ["/tmp"]
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    volumes:
      - /srv/erptek/hermes/staff-brain/data:/opt/data
    environment:
      - API_SERVER_ENABLED=true
      - API_SERVER_HOST=0.0.0.0         # inside the container; publish only to the docker network / 127.0.0.1
    ports: ["127.0.0.1:8642:8642"]      # Paperclip reaches it via reverse proxy with TLS, never raw
    networks: [staff-brain-net]
networks:
  staff-brain-net: {}                   # egress controlled as below; sales uses its own network and port (8643)
```
Run `hermes -p` is **not** needed inside the container: the container's HERMES_HOME *is* the profile, so
`gateway.standalone: true` and no multiplexing. Tools with `terminal` run inside the container, which is the sandbox.

## Egress allowlist (default deny, enforced outside the container: host nftables / a forward proxy / cloud firewall)
Observed on the dev box (Hermes tried these on its own; all blocked here with no functional harm):
`hermes-agent.nousresearch.com` (model catalog, falls back to `raw.githubusercontent.com`), `openrouter.ai`, `huggingface.co`
(origin of this one not identified; VERIFY with a packet capture, it may be a tokenizer/embedding fetch).

| Container | Allow (443) | Why |
|---|---|---|
| both | the **one** model provider endpoint chosen (see below) | inference |
| both | `raw.githubusercontent.com`, `hermes-agent.nousresearch.com` | model catalog; optional, deny if Hermes degrades gracefully (it did here) |
| staff-brain | `api.telegram.org` | Telegram bot |
| staff-brain / sales | `bot-api.zaloplatforms.com` | Zalo, only in the container that runs the Zalo plugin |
| sales | Odoo host (internal, via private network) | read-only `odoo-mcp` |
| both | NTP/DNS to the resolver only | |
Deny everything else, including cloud metadata `169.254.169.254`. Log denials and review them for the first week.
Hermes also has an optional `hermes egress` (iron-proxy) that keeps real provider keys out of the *terminal sandbox*
(Docker backend only); it protects keys from a prompt-injected agent but is not a replacement for the network allowlist.

## Secrets and tokens
- **One bot token per profile, never shared**: `TELEGRAM_BOT_TOKEN` (BotFather, one bot per role), `ZALO_BOT_TOKEN` (one
  Zalo Bot per role). Hermes clones refuse to copy channel tokens for this reason: two gateways on one token fight over polling.
- Set `TELEGRAM_ALLOWED_USERS` (numeric IDs) and `ZALO_ALLOWED_USERS` explicitly. Never `*_ALLOW_ALL_USERS`.
- `API_SERVER_KEY`: random >= 32 bytes, distinct per profile; Paperclip stores the matching value as `agentDefaultsPayload.apiKey`.
  Do not reuse it as the Paperclip agent key (different direction, per Paperclip's onboarding doc).
- Provider key (`ANTHROPIC_API_KEY` or chosen provider) goes only into the containers that need it; one key per
  profile where the provider allows, so spend can be attributed and revoked separately.
- Dev-box finding: **the agent's terminal tool sees every variable in the profile `.env`** except well-known provider/gateway
  names (`API_SERVER_KEY` was stripped, a custom variable was not). Treat anything in that container's `.env` as readable by
  a prompt-injected agent, which is another reason to keep each container's `.env` minimal (its own bot token + provider key + API key).
- Store the master copies in the team secret manager, render `.env` at deploy time, never commit.

## Real model provider
Replace the stub in `config.yaml` (`model.provider`/`default`; for an Anthropic-direct setup use Hermes' `anthropic` provider
and `ANTHROPIC_API_KEY`). Decide with EAO ADR-0004's owners; things to VERIFY with the real model:
1. tool-calling through MCP with Vietnamese queries, and that the answer carries the `Nguồn / Source:` citation;
2. `tools.tool_search.enabled` default (`auto`) puts MCP tools behind the `tool_search/tool_describe/tool_call` bridge; check
   the chosen model uses it well, else set `off` (the spike uses `off`; only 1 to 7 tools per profile);
3. **per-turn cost**: the stub log shows extra background model calls per conversation (title generation and a
   "review the conversation and update the skill library" pass). Find and set the off-switches or budget for 2 to 3x calls;
4. 64K minimum context is enforced by Hermes; the provider's window must be >= 64K.

## Upgrade pinning
- Pin Hermes by image digest and by Git SHA (this spike: `cb11094936c89ba1831afe533de9b4aae05798bf`). Hermes ships
  frequent canary builds (236 commits after v0.22.7 in the week of this spike) and has a self-update command: **disable
  `hermes update`** (read-only image, no auto-update flags) and upgrade only by changing the digest.
- Upgrade procedure: pull the new digest in staging with the stub + `tests/` (`pytest -m live`) green, diff `config` schema
  migrations (the entrypoint runs non-interactive config migrations at boot; set `HERMES_SKIP_CONFIG_MIGRATION=1` and migrate
  deliberately), then roll one profile at a time, keeping the previous digest for rollback. Back up each `data/` volume first.
- Plugins (Zalo) are pinned by SHA from our own fork, per `zalo-plugin-review.md`. MCP servers are pinned in their own images/venvs.
- Python dependencies are exact-pinned by Hermes itself; use its lockfile (`uv.lock`) when building a custom image: `uv sync --frozen`.

## Smoke test after deploy (per container)
1. `curl https://<host>/health` returns ok; `/v1/models` without a key returns 401; with the key returns 200.
2. From Paperclip: join request with `adapterType: hermes_gateway`, `apiBaseUrl` (HTTPS), `apiKey`; then `/v1/capabilities`,
   `/v1/runs` + SSE + stop (the checks `pnpm smoke:hermes-gateway-e2e` runs).
3. Telegram: DM from an allowlisted ID gets an answer with a citation; a non-allowlisted ID gets nothing.
4. Zalo (separate container): the three checks in `zalo-plugin-review.md` condition 6.
5. Cron: create the digest job, confirm a run and that delivery goes where intended (the spike used `deliver: local`).
6. Isolation: from inside staff-brain, `ls /opt/data` shows only its own state; there is no path to the sales `.env`.
7. Egress: trigger a normal turn and check the firewall logs only show allowlisted hosts.

## Backups and ops
Back up `data/` (sessions, memory, `state.db`, cron jobs) nightly, encrypted. Memory and sessions contain customer text:
retention policy and PDPL review before enabling Zalo history or long-term memory. Monitor: container health, gateway
log, `cron` ticker heartbeat (`hermes cron status`), model spend per key.
