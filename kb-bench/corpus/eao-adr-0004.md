---
id: eao-adr-0004
title: "ADR-0004: Hermes Agent as the business-assistant runtime, one profile per role"
source_url: https://erptek.atlassian.net/wiki/spaces/E/pages/21332022
lang: en
bin: PRJ-02
---

**Status:** Proposed (pending the Phase 0 spike) · **Date:** 2026-11-05

## Context

Employees need assistants in the channels they already use (Zalo, Telegram, email, Teams), with schedules, skills and tools. Hermes Agent (MIT) provides about 20 channels plus a community Zalo plugin, mature cron, self-improving skills, an MCP client, many model providers including local ones, and an OpenAI-compatible API server. Its SECURITY.md states that it is a single-tenant personal agent, and that the operating system is the only real security boundary.

## Decision

- Use Hermes for business assistants, both at HQ and in client cells.
- One Hermes profile per role (shared by a small trusted team) or per employee, each in its own container with its own secrets, Odoo user and channel token.
- An egress allowlist on every container.
- Pin versions, and review community plugins (Zalo) before install.
- Company knowledge lives in the knowledge engine (ADR-0007); Hermes memory holds personal preferences only.

## Consequences

Role packs (SOUL.md + skills + tools + policies) become an ERPTEK product asset. We own upgrade testing. Per-employee containers cost memory, so start with role-level profiles.
