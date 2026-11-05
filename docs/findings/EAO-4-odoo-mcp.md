# EAO-4: Odoo 19 read-only MCP server prototype

Verdict on the acceptance criteria: all three met on a local Odoo 19.0 (commit 38283060, Sep 2026).
`odoo-mcp`: `pytest -q` = 23 passed (live Odoo, non-admin key).

## What worked
- Odoo 19 from source on Python 3.13 and the local PostgreSQL 16; db `eao_spike` with demo data.
- User `agent.sales@erptek.local` in only *Sales / User: Own Documents Only* + *Inventory / User*
  (a test proves via admin that no Administration/Settings group is held). Key made with
  `res.users.apikeys._generate` in `odoo shell` (needs `.sudo()` for a non-expiring key).
- MCP server (FastMCP, `mcp` 1.30) over stdio and streamable-http: list partners, list products, read one sale order
  plus its lines, `server_info`. An MCP client session over stdio passes end to end.
- Odoo's own record rules work through the key: an order owned by admin (`S-HIDDEN-ADMIN`) is invisible to the
  agent although `sale.order` is allowlisted (`get_record` says "not found or not accessible").

## Transport used
**JSON-2** (`POST /json/2/<model>/search_read`, `Authorization: bearer <key>`). It exists in 19.0 (`addons/rpc/controllers/json2.py`,
`auth='bearer'`). Auto-detected; XML-RPC fallback is implemented and tested (forced), but the *auto* fallback on a real
Odoo 17/18 was not run. Gotcha: a bad key returns 401; with several DBs JSON-2 needs `X-Odoo-Database` or a db-filter.
`/web/webclient/version_info` (unauthenticated) supplies the version.

## Odoo-on-3.13 issues
- `psycopg2==2.9.10` and `python-ldap==3.4.4` pins fail to build (no libpq / libldap headers). Used `psycopg2-binary`
  and skipped python-ldap (only LDAP auth needs it). Everything else in requirements.txt (lxml 5.4, Pillow 11.1, gevent 24.11) installed as wheels.
- Odoo 19 no longer loads demo data by default; first init produced an empty DB. Need `--with-demo`.
- In 19 the user field is `group_ids` (was `groups_id`); `all_group_ids` is the computed one.
- Warning only: running as root; `http_interface` default 0.0.0.0.

## What the allowlist blocks
Unlisted models (`res.users`, `account.move`, `ir.config_parameter` tested); unlisted fields (`res.partner.vat`),
including in `domain`, and dotted paths (`partner_id.vat`). Relational fields accept only `=`, `!=`, `in`, `not in` with integer ids: a text value on a many2one goes through the target's `name_search`, which matches hidden fields such as `res.partner.vat` (found in review, fixed before commit);
non-simple operators (`=like`, `child_of`, ...), nested/sub-query values, `limit > 200`.
Important: without it the agent could read much more: Odoo lets any internal user `search_read` `res.users` (we saw logins).
The Odoo ACL alone is not enough; the allowlist is the real boundary.

## Gaps for Phase 1
- Draft-write tools (create quotation draft, never confirm) need a second policy section + explicit tool per action; not built.
- `erptek_agent_bridge` (custom Odoo module): not built. It should give per-agent audit, a server-side field allowlist/
  rate limit inside Odoo, and a groups-based "agent" role, so the MCP layer is not the only guard.
- Odoo 17/18 customers: JSON-2 absent, only XML-RPC/JSON-RPC; fallback coded, not verified there. API-key semantics differ slightly.
- No inbound auth on streamable-http; one key per process (no per-caller identity); no audit log; no pagination/offset or count tool;
  many2one come back as `[id, name]`; multi-company and `context` (lang, company) not handled.
- Not tested with real Hermes or Paperclip configs.

## Time spent and risks
About 45 min wall clock (Odoo clone+install ~10 min, init twice ~2.5 min, rest coding/tests).
Risks: `mcp` 2.x is already out and breaking (pinned <2); `qty_available` is computed and may be slow on big stock;
the key is non-expiring and stored in plain `.env`; allowlist and Odoo-side permissions can drift apart.

## Verdict on ADR-0001/0002
(The ADR texts are not in this repo; judged from the brief only.) This spike supports both: an agent can read Odoo 19 safely with its own non-admin key behind a server-side allowlist, but I
did not test the write path, so approval-gated drafts remain unproven.


## Review notes carried into Phase 1 (reviewer verdict: PASS WITH NOTES)
- Fixed before commit: relational-field oracle via `name_search` (see above), with tests.
- EAO-28: the agent's Odoo groups (Sales User, Inventory User) can still write inside Odoo, so a leaked key bypasses this server. Phase 1 needs a read-only agent group or scoped key, and key expiry.
- EAO-28: the streamable-HTTP transport has no inbound auth; refuse non-loopback binds without auth.
- EAO-33: add the relational and injection cases to the prompt-injection suite.
- Spike-only shortcuts: hard-coded local DB password, Odoo listening on 0.0.0.0 on the dev box, XML-RPC fallback over plain HTTP if `ODOO_URL` is http.
