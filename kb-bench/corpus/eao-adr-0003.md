---
id: eao-adr-0003
title: "ADR-0003: Paperclip as the control plane for ERPTEK's agent workforce"
source_url: https://erptek.atlassian.net/wiki/spaces/E/pages/21200916
lang: en
bin: PRJ-02
---

**Status:** Proposed (pending the Phase 0 spike) · **Date:** 2026-11-05

## Context

We already run many agent sessions (Claude Code lanes, ops sessions, the Hermes bot) across WUAMYA, Odoo projects and the site. Coordination, cost and audit are manual. Paperclip (MIT) provides an org chart, goal-linked issues, heartbeats, atomic checkout, approvals, budgets, routines, an activity log, an MCP gateway, and adapters for Claude Code and Hermes (`hermes_local`, `hermes_gateway`).

## Decision

- Run one self-hosted Paperclip instance at ERPTEK HQ: authenticated + private mode, behind Tailscale; external PostgreSQL with backups; pinned version, upgraded monthly after a staging rehearsal.
- Start with the companies "ERPTEK Delivery" (the delivery factory) and "ERPTEK Ops" (sales and internal assistants).
- Deploy a separate Paperclip instance for a client only when the client buys a managed agent workforce. Never host several clients in one instance.

## Alternatives

Build our own orchestrator: too costly. n8n: no org chart or budgets. Hermes Kanban: single-profile only.

## Consequences / risks

No SSO yet. Fast upstream changes. Secrets bound to an agent are readable by it. A second task system (mitigated by ADR-0006).

Exit criterion for Accepted: the Phase 0 spike shows a Claude Code agent and a Hermes agent completing tasks with approvals and budgets, on our VPS, within one week of effort.
