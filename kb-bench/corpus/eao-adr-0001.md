---
id: eao-adr-0001
title: "ADR-0001: Odoo (or the client's ERP) is the system of record; agents write only drafts"
source_url: https://erptek.atlassian.net/wiki/spaces/E/pages/21364771
lang: en
bin: PRJ-02
---

**Status:** Proposed · **Date:** 2026-11-05

## Context

Agents that touch money, stock and customer commitments create risk: prompt injection, wrong answers, and accountability gaps. Our clients' trust rests on their ERP figures being right.

## Decision

- The ERP (Odoo 19 CE where we implement it, otherwise the client's system) is the single source of truth for transactions and master data.
- Agents never access the database. They use the ERP's API through our MCP tools, each with its own least-privilege user.
- Every agent write is a draft. Confirming, posting or sending needs a human approval recorded in the ERP (`erptek.approval.request` in Odoo), and a payload hash blocks execution if the record changed after approval.

## Consequences

- Slower full automation. The route to more autonomy is per-action policies (for example, auto-approve reminders under a threshold) decided per client, never by default.
- We must build and maintain the bridge module and the approval UX on Zalo and Telegram.
- The audit trail lives in the client's own system, which is good for compliance and handover.
