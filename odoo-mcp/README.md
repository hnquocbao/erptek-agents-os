# odoo-mcp: read-only Odoo 19 MCP server (EAO-4 spike)

Lets an agent read Odoo through its **own non-admin user + API key**, behind a **server-side allowlist**.
Odoo's ACLs and record rules still apply on top of the allowlist.

Tools: `search_records(model, domain, fields, limit<=200)`, `get_record(model, id, fields)`, `server_info()`.
No write, create, unlink or raw `execute_kw` exists in the code: the client hard-codes `search_read`.

Transport to Odoo: JSON-2 (`POST /json/2/<model>/search_read`, `Authorization: bearer <key>`), auto-detected;
falls back to XML-RPC (login + key as password) when `/json/2` is missing (Odoo < 19). `ODOO_TRANSPORT=json2|xmlrpc|auto`.

## Run
```bash
../infra/odoo/run.sh start && ../infra/odoo/run.sh agent-user   # Odoo + .env (see ../infra/odoo/README.md)
python3 -m venv .venv && .venv/bin/pip install -e '.[test]'
.venv/bin/pytest -q                                              # needs live Odoo on :8069
.venv/bin/python -m odoo_mcp                                     # stdio
.venv/bin/python -m odoo_mcp --transport streamable-http --port 8765   # http://127.0.0.1:8765/mcp
```
Config: `.env` (`ODOO_URL`, `ODOO_DB`, `ODOO_LOGIN`, `AGENT_API_KEY`; see `.env.example`), `ODOO_MCP_POLICY` (default `policy/sales.yaml`).
`mcp` is pinned `<2` (2.x renames FastMCP to MCPServer; not evaluated).

## Allowlist (`policy/sales.yaml`)
Models with explicit field lists. A model, field, domain field (no dotted paths, only `id` extra), operator
(`= != < <= > >= in, not in, like, ilike, not ilike`; logical `& | !`) or `limit > 200` outside the policy is
refused with a clear error before any request is sent to Odoo. Result rows are filtered to allowed fields again.

## Registering with an agent
Hermes `config.yaml`:
```yaml
mcp_servers:
  odoo_sales:
    command: /home/user/erptek-agents-os/odoo-mcp/.venv/bin/python
    args: ["-m", "odoo_mcp"]
    env:
      ODOO_URL: http://localhost:8069
      ODOO_DB: eao_spike
      ODOO_LOGIN: agent.sales@erptek.local
      AGENT_API_KEY: "${ODOO_AGENT_API_KEY}"
```
(Key names follow Hermes's documented stdio `command/args/env` shape; not tested against a Hermes install in this spike.)

Paperclip MCP gateway: register either the stdio command above, or the HTTP endpoint
`http://127.0.0.1:8765/mcp` (streamable-http) as an MCP server for the agent; give each agent its own
Odoo user and key, never share one. The HTTP mode has no inbound auth yet: bind to localhost or put the gateway in front.
Not tested against Paperclip in this spike.
