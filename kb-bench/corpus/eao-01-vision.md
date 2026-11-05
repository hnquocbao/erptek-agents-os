---
id: eao-01-vision
title: "01 · Vision & core engines"
source_url: https://erptek.atlassian.net/wiki/spaces/E/pages/21299203
lang: en
bin: PRJ-02
---

**Status:** Proposal from the CTO office, for CEO decision. Written 5 Nov 2026.

## What ERPTEK sells, and what has to exist behind it

The public site (erptek.net) promises four connected offers to owners of small and mid-sized companies: advice on their current situation; data and workflow readiness for AI; a company second brain; agent assistants for employees. Odoo implementation is one tool inside that offer, not the offer itself. We implement Odoo when the client's systems and needs call for it. Otherwise we connect to what they already run.

To deliver that repeatably, ERPTEK needs a small set of **core engines**, which we reuse on every engagement and run ourselves first. We call the whole thing the **ERPTEK Agents OS (EAO)**.

## The engines

1. **Control plane**: org chart of humans and agents; goals, projects, tasks, heartbeats, approvals, budgets, audit. Proposed base: Paperclip (MIT), self-hosted at ERPTEK HQ.
2. **Agent runtime**: role assistants for staff with tools, memory, channels (Telegram, Zalo, email, Slack/Teams) and schedules. Hermes Agent, one container or profile per role/employee; Claude Code / Codex for engineering agents.
3. **Knowledge engine (second brain)**: ingest, label, version and serve company knowledge with sources and access rules. Our own service: PostgreSQL + pgvector, hybrid search, labelled "bins" with an owner and a freshness date, exposed over MCP. One per company.
4. **Integration engine**: safe, typed access to business systems. Reads are free; writes are drafted and need approval. MCP servers: `erptek-odoo-mcp` plus connectors for MISA, KiotViet, Haravan, Google Sheets/Excel; an Odoo bridge module.
5. **Governance & observability**: identities, least privilege, approvals, audit, cost per client, evals, PDPL compliance.
6. **Delivery factory**: how ERPTEK builds, with Controller/Implementer/Reviewer/Scout/Checker/Translator/Jira clerk/Ops roles, using Claude Code agents under Paperclip with Jira as the delivery record.

## Principles

1. The system of record stays the system of record. Agents never write to its database; every write starts as a draft a human approves.
2. Readiness before automation. No agent goes live on an unlabelled warehouse.
3. One integration contract: agents talk to MCP tools, not to Odoo or MISA directly.
4. Isolation by infrastructure, not by code: each client gets its own cell.
5. Dogfood first: every engine runs inside ERPTEK before we sell it.
6. Humans own decisions; agents own drafts.
7. Vietnamese first: copy, documents, channels (Zalo), e-invoice and data residency are designed for Vietnam from the start.

## How the engines fit an engagement

Already on Odoo: connect engines 2 to 5 through the bridge module and `erptek-odoo-mcp`. No real ERP and Odoo fits: Odoo 19 CE implementation, then the engines on top. Other systems (MISA, KiotViet, SAP B1, spreadsheets): connectors behind the same MCP contract; Odoo is not pushed.
