---
id: eao-adr-0005
title: "ADR-0005: Single-tenant client cells"
source_url: https://erptek.atlassian.net/wiki/spaces/E/pages/21364787
lang: en
bin: LEG-02
---

**Status:** Proposed · **Date:** 2026-11-05

## Context

Both Hermes and self-hosted Paperclip isolate tenants only at the application level. Vietnamese personal data law, and clients' confidentiality expectations, make cross-client leakage unacceptable.

## Decision

- Each client gets a cell: its own VM or VPS (or a dedicated project in a cloud account), Docker Compose stack, database, backups, model provider key with a spend cap, and secrets.
- A cell contains the client knowledge engine, Hermes role containers, MCP servers, and optionally the client's Odoo if we host it.
- HQ reaches cells only through the deploy pipeline, health endpoints and task metadata. HQ never stores client business data.

## Consequences

Higher infrastructure cost per client, priced into the managed service. We need cell templates (Terraform/Ansible or a compose bundle), plus central monitoring and upgrade automation. Clean handover: a client can take its cell in-house.
