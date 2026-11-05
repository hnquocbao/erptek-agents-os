# Local Odoo 19 (EAO-4 spike)

Odoo 19.0 from source, no Docker. Reuses the local PostgreSQL (see `../postgres.md`, role `odoo`/`odoo`).

| Item | Location |
|---|---|
| Odoo source (`git clone --depth 1 -b 19.0`) | `/home/user/src/odoo` |
| Python venv (3.13) | `/home/user/src/odoo-venv` |
| Database | `eao_spike` (demo data; modules base, contacts, sale_management, stock, crm) |
| URL | http://localhost:8069 (admin/admin from demo data) |
| Log / pid | `/home/user/src/odoo-eao_spike.{log,pid}` |

## Setup (one-off)
```bash
git clone --depth 1 -b 19.0 https://github.com/odoo/odoo /home/user/src/odoo
python3 -m venv /home/user/src/odoo-venv
# Python 3.13: psycopg2 and python-ldap pins do not build (no libpq-dev / libldap headers).
grep -v -E '^(psycopg2|python-ldap|pypiwin32|rl-renderPM)' /home/user/src/odoo/requirements.txt > /tmp/req.txt
/home/user/src/odoo-venv/bin/pip install -r /tmp/req.txt psycopg2-binary
./run.sh init         # creates DB WITH demo data (~75 s). Odoo 19 defaults to NO demo, hence --with-demo
./run.sh agent-user   # creates agent.sales@erptek.local + API key -> ../../odoo-mcp/.env (gitignored)
```
## Day to day
`./run.sh start | stop | status`. `start` is idempotent (pid file). The db-filter is pinned to `eao_spike`,
so JSON-2 calls do not need an `X-Odoo-Database` header (the MCP server sends it anyway).

`create_agent_user.py` creates the user in groups *Sales / User: Own Documents Only* and
*Inventory / User* only (not Settings/Administration), seeds one order owned by admin
(`S-HIDDEN-ADMIN`, used by the record-rule test) and one owned by the agent, and mints a non-expiring API key.
Re-running mints a further key and rewrites `.env`.
