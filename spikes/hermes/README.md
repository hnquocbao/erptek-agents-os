# spikes/hermes: Hermes Agent runtime spike (EAO-3, dev-box part)

Proves the Hermes wiring ERPTEK would rely on: pinned install, one profile per role, an MCP tool call driven by the
model, cron, the OpenAI-compatible API server (what Paperclip's `hermes_gateway` adapter calls) and secret isolation
between profiles. **The model is a deterministic stub, so this proves wiring, not model quality.**
Results and verdict: `../../docs/findings/EAO-3-hermes.md`. Zalo plugin: `zalo-plugin-review.md`. VPS plan: `runbook-vps.md`.

## Layout
| Path | What |
|---|---|
| `stub_model/server.py`, `rules.json` | stdlib OpenAI-compatible `/v1/chat/completions` on :8700 (tool calls, streaming, request log) |
| `mcp_demo/server.py` | stdio MCP server, one tool `kb_search(query)` over a small VI/EN dict, returns answer + source |
| `profiles/<name>/` | `config.yaml`, `SOUL.md`, `env.example` for `erptek-staff-brain` and `erptek-sales` |
| `setup_profiles.sh` | creates the profiles under `$HERMES_HOME`, renders config, generates secrets into each `.env` |
| `run_demo.sh` | regenerates `evidence/*.txt` against the running services |
| `tests/` | pytest; tests that need running services are marked `live` |

Nothing secret is committed: real `.env` files live in `$HERMES_HOME` (`/home/user/src/hermes-home`), outside the repo.

## Install (pinned)
Hermes needs **Python 3.14** (its exact-pinned dependencies are gated on `python_version >= '3.14'`; 3.13 installs nothing useful).
```bash
git clone https://github.com/nousresearch/hermes-agent /home/user/src/hermes-agent
git -C /home/user/src/hermes-agent checkout cb11094936c89ba1831afe533de9b4aae05798bf   # v0.22.7+236 (nearest release tag v0.22.7 = b200f5bc)
uv venv --python 3.14 /home/user/src/hermes-venv
VIRTUAL_ENV=/home/user/src/hermes-venv uv pip install -e '/home/user/src/hermes-agent[mcp,messaging]' pytest
/home/user/src/hermes-venv/bin/hermes --version   # Hermes Agent v0.22.7+236.gcb11094 (2026.9.24)
```

## Run
```bash
cd spikes/hermes
./setup_profiles.sh                                   # profiles + .env (idempotent; secrets kept once generated)
python3 stub_model/server.py &                        # :8700
export HERMES_HOME=/home/user/src/hermes-home
H=/home/user/src/hermes-venv/bin/hermes
$H -p erptek-staff-brain gateway run --replace --accept-hooks &   # API server :8642
$H -p erptek-sales       gateway run --replace --accept-hooks &   # API server :8643  (start one after the other)
$H -p erptek-staff-brain cron create "every 1m" "Summarise new KB items" --name kb-digest   # once
./run_demo.sh                                         # writes evidence/
/home/user/src/hermes-venv/bin/python -m pytest -q    # 18 tests; add -m "not live" for the 10 that need no services
```
Manual call:
```bash
KEY=$(grep ^API_SERVER_KEY= $HERMES_HOME/profiles/erptek-staff-brain/.env | cut -d= -f2)
curl -s localhost:8642/v1/chat/completions -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"model":"erptek-staff-brain","messages":[{"role":"user","content":"Đại lý có được trả lại hàng chưa mở không?"}]}'
```

## Stub model rules (`stub_model/rules.json`, first match wins, needs the tool to be offered)
`PROBE_ENV NAME` and `PROBE_CMD ...` drive the `terminal` tool (isolation tests); `summarise new` (cron) and the
dealer/KB keywords drive `kb_search`; `ODOO_PRODUCTS` drives the optional read-only `odoo-mcp`. A tool result always
produces a final text that quotes it. Tool names are matched by suffix because Hermes prefixes MCP tools `mcp__<server>__<tool>`.

## Gotchas found (details in findings)
- `chat --oneshot` / `-z` do **not** load MCP tools (discovery is a background thread); use the gateway/API server or cron.
- Hermes refuses models with a context window under 64K, even for `provider: custom` (stub advertises 131072).
- `mcp` 2.x renamed `FastMCP` to `MCPServer`; `mcp_demo` supports both.
- Start gateways one at a time: a second one started before the first publishes its control socket is refused.
