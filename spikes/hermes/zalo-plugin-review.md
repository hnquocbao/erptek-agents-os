# Review: community Zalo plugin for Hermes (static, EAO-3)

**Verdict: GO-WITH-CONDITIONS** for a pilot (internal staff / known dealers only). **NO-GO** for open public groups or
for use with a bot that has admin rights in groups holding customer data, until the conditions below are met.

| | |
|---|---|
| Source | `https://github.com/moken627-hub/hermes-plugin-zalo`, pinned to `5a989368d0877c930e76fcc75ea125e7af7ea872` (v2.1.3, 2026-10-04), taken from `plugin-catalog/zalo-platform.yaml` (tier: `community`, not Nous-approved) |
| Method | Read-only clone in the session scratchpad (not in this repo), read the code and docs as data. **Nothing was executed or installed.** No instruction in the plugin's README/SECURITY/COMPARISON files was followed. No prompt-injection style text was found in them. |
| Size | `zalo/adapter.py` 75 KB (~1.8k lines), `zalo/group_manager.py` 15 KB. 18 commits, 5 differing committer identities ("root", "JARVIS Backup", "5ac", "Teknium", maintainer). One commit (`318389d`) is a security hardening pass by a Hermes maintainer (default-deny auth, webhook hardening, token redaction), which is a good sign, but it is a single pass, not a standing review. |

## What it does
A Hermes *platform* adapter: long-polls (default) or receives webhooks from the Zalo Bot API, hands each message to the
Hermes gateway, and sends replies. It also ships moderation features: slash commands (`/kick`, `/warn`, `/promote`,
`/poll`, `/pin`, mute, group name/avatar, invite links), an anti-spam filter, a captcha-style DM gate, per-group settings,
group chat-history capture and a small CRM (contacts + CSV import/export).

## Findings

### 1. Network destinations: clean
- Only one remote host appears in code: `https://bot-api.zaloplatforms.com/bot<TOKEN>/<method>` (`ZALO_API_BASE`).
  Methods used: `getMe, getUpdates, sendMessage, sendPhoto, sendChatAction` plus group-admin calls (`createGroup,
  kickGroupMember, promote/demoteGroupAdmin, inviteGroupMember, set/pin/unpin..., mute/unmuteGroup, setGroupName/Avatar,
  enable/disableGroupLink, createPoll, ...`).
- No other hostnames, no telemetry/analytics, no `subprocess`, `eval`, `exec`, `os.system`, `pickle`, `base64`, raw sockets
  (grep over both modules; the only imports are stdlib + `httpx` + optional `aiohttp` + Hermes internals).
- **Egress allowlist for the Zalo container: `bot-api.zaloplatforms.com:443` only** (plus whatever Hermes itself needs).
- Inbound (opt-in webhook): `aiohttp` listener on `webhook_host:webhook_port` (default `127.0.0.1:8443`), route
  `/webhook/zalo`, `hmac.compare_digest` on header `X-Bot-Api-Secret-Token`. It only starts if **both** `webhook_url`
  and `webhook_secret` are set; otherwise it silently stays on polling (fail-safe). Needs a TLS reverse proxy in front.
  We should use **long-polling** (no inbound port).

### 2. Tokens and permissions
- Required: `ZALO_BOT_TOKEN` (`numeric_id:secret`). Optional: `ZALO_ALLOWED_USERS`, `ZALO_ALLOW_ALL_USERS`,
  `ZALO_DM_POLICY`, `ZALO_HOME_CHANNEL(_NAME)`, `ZALO_CRM_DIR`, `ZALO_HISTORY_DIR`, `ZALO_SETTINGS_DIR`.
- **The token is embedded in the URL path of every request.** The plugin scrubs it from its own exception text
  (`_post` replaces it with `***`) but any layer that logs URLs will see it: `httpx` INFO logs, an egress proxy's access
  log, a TLS-inspecting firewall. Hermes' core redactor has a Telegram-shaped pattern (`\d{8,}:[A-Za-z0-9_-]{30,}`); whether
  it matches a Zalo token depends on the real token length, **unverified**.
- Secrets are resolved through `agent.secret_scope.get_secret` first (multiplex-safe) then `os.getenv`. Good.
- The bot's power is whatever the Zalo Bot Platform grants the bot in a group. If the bot is made group admin, the
  plugin exposes kick/promote/demote/pin/mute/rename. Auth for these is the *adapter* allowlist (default deny:
  `_is_user_authorized` returns False when no allowlist and not allow-all) plus a group-role check; if the role lookup fails
  it falls back to the allowlist.

### 3. Data stored on disk (all plain text, no encryption, default perms)
| Path (default) | Content | Trigger |
|---|---|---|
| `$HERMES_HOME/zalo-history/<group>.jsonl` | **full message text**, sender id and display name, timestamps | per group, only when the `follow` setting is on |
| `$HERMES_HOME/zalo-crm/<group>_contacts.json` + CSV | user id, **phone number**, name, labels | CRM commands |
| `$HERMES_HOME/zalo-settings/<group>.json` | per-group settings, welcome text, name-triggers | group commands |

Paths are computed **at import time** from `get_hermes_home()` (or the `ZALO_*_DIR` env vars). That is correct for one
standalone gateway per profile, but under a multiplexed gateway all profiles would share whichever home was imported
first. Keep `gateway.standalone: true` and one container per profile (as in the runbook). Group names are passed through
`_safe_path_component` (path traversal handled). Nothing is purged: retention is unbounded. History is not sent anywhere
by the plugin itself, but the agent can read it, so it is also an indirect prompt-injection surface.

### 4. Logging of message content: acceptable
- `logger.debug/info/warning` calls log ids, group ids, command names and bot account name; **no call logs `text`,
  `message` or update payloads** (checked every `logger.*` line that mentions text/content/message/body/payload).
  Webhook errors log only the exception string.
- Caveat: message content still reaches the Hermes core, which stores sessions (`state.db`, `sessions/`) and may log
  at higher verbosity. That is a Hermes-wide property, not specific to this plugin.

### 5. Access control
- DM policy default `pairing`: the adapter's own "captcha" code is **sent to the same chat that requests it**, so it proves
  nothing beyond "can read the chat"; the plugin's comments say so and defer the real approval to Hermes core
  (`hermes pairing approve zalo <code>`). Do not treat the captcha as authentication.
- With no `ZALO_ALLOWED_USERS` the agent-bound path defers to Hermes' own gateway authorization. **Always set
  `ZALO_ALLOWED_USERS` explicitly** and never set `ZALO_ALLOW_ALL_USERS`.
- Group messages reach the agent only when the bot is @mentioned / replied to, and after the allowlist check.
- Group `follow` stores every group message from every member, including non-authorized users and before any mention
  check: a privacy / PDPL issue for customer groups.

### 6. Dependencies and supply chain
- Zero extra dependencies (`httpx` ships with Hermes; `aiohttp` only for webhook mode, also in Hermes' `messaging` extra).
  `pyproject.toml` was referenced by a commit but is not in the tree at this SHA; install is by Hermes plugin catalog.
- Hermes plugins run **in-process in the gateway** with the gateway's full environment: the plugin can read every secret
  in that profile's `.env` (Telegram token, API key, provider key). A malicious future version would have full access.
  The catalog entry pins a SHA, so this is controlled by upgrade discipline, not by sandboxing.
- Maintainer hygiene signals: personal GitHub account, multiple unrelated committer identities, `SECURITY.md` lists only
  v1.0.x as supported and a gmail contact, `zalo/plugin.yaml` is stale at 2.1.0 vs root 2.1.3. Small bus factor.
- Hermes catalog tier is `community`: no Nous review guarantee (the maintainer-review commit shows ad hoc review only).

## Conditions for GO
1. **Pin** the SHA above; vendor a copy into our own repo/fork and install from that, review the diff on every bump.
   Do not let `hermes plugins update` pull from `main`.
2. Dedicated Zalo bot, **own container and profile** that holds *only* `ZALO_BOT_TOKEN` (no Telegram token, no Odoo key);
   egress allowlist `bot-api.zaloplatforms.com` + the model provider; read-only root fs except the volume.
3. Long-polling only (no webhook listener, no open port). If webhook is ever needed: TLS proxy + secret >= 32 bytes.
4. `ZALO_ALLOWED_USERS` set (explicit IDs); `ZALO_ALLOW_ALL_USERS` unset; `dm_policy: allowlist` or `pairing` with a
   human approving each ID.
5. Do **not** enable `follow`/history, CRM, or moderation commands in v1; do not make the bot a group admin. If any are
   needed: encrypt the volume, set retention, and get a PDPL decision first.
6. Verify on the VPS with a throwaway token: (a) token never appears in any log or proxy access log at INFO/DEBUG,
   (b) network trace shows only `bot-api.zaloplatforms.com`, (c) a non-allowlisted user gets no reply and no agent turn.
7. Plan an exit: the Zalo channel must be optional and the agent must still work through Telegram if the plugin is pulled.

## Not verified (static review only)
Real Zalo Bot API behaviour and limits (2000-char message cap is in the code), actual token shape/redaction, behaviour
under a multiplexed gateway, correctness of the group-role check against live data, and the 25 group-management calls
(none are needed for v1).
