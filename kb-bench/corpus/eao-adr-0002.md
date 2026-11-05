---
id: eao-adr-0002
title: "ADR-0002: MCP is the integration contract between agents and business systems"
source_url: https://erptek.atlassian.net/wiki/spaces/E/pages/21299239
lang: en
bin: PRJ-02
---

**Status:** Proposed · **Date:** 2026-11-05

## Context

Clients run Odoo, MISA, KiotViet, Haravan, SAP B1 or spreadsheets. Our agents (Hermes, Claude Code) and the control plane (Paperclip) all speak MCP. Paperclip also has an MCP gateway with per-tool policies (Allowed / Ask first / Off), approvals and an audit trail.

## Decision

- Agents reach business systems only through MCP servers we own (`erptek-odoo-mcp`, `kb-mcp`, connectors built on one SDK).
- Tools are typed and allowlisted, and named by business action (`draft_quotation`), not by generic RPC.
- No raw `execute_kw` is exposed.
- At HQ, calls go through Paperclip's MCP gateway. In client cells, Hermes connects directly to the cell's MCP servers.

## Consequences

- Changing a client's back office means swapping connectors, not rewriting agents or skills.
- We carry the cost of building and testing connectors. Start with Odoo and Google Sheets, then MISA and KiotViet.
- Note that Paperclip's `/mcp` endpoint mode is not policy-governed (per its docs), so use the gateway path.
