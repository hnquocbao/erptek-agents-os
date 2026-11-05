# ERPTEK Agents OS (EAO)

Core engines behind erptek.net: control plane (Paperclip), agent runtime (Hermes Agent), knowledge engine, integration engine (Odoo MCP + bridge), governance, delivery factory.

Design and decisions: Confluence space EAO. Backlog: Jira project EAO.

## Layout
- `spikes/paperclip/`: EAO-2, Paperclip control-plane spike
- `spikes/hermes/`: EAO-3, Hermes Agent runtime spike
- `odoo-mcp/`: EAO-4, `erptek-odoo-mcp` prototype (read-only)
- `kb-bench/`: EAO-5, Vietnamese retrieval and embedding benchmark
- `docs/findings/`: one findings file per spike (mirrored to Confluence)
- `infra/`: local dev helpers (Postgres, Odoo)

Phase 0 spikes are throwaway-quality code that answers questions; production code starts in Phase 1.
