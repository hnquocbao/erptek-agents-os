---
id: eao-adr-0007
title: "ADR-0007: Our own knowledge engine on PostgreSQL + pgvector"
source_url: https://erptek.atlassian.net/wiki/spaces/E/pages/21332054
lang: en
bin: PRJ-02
---

**Status:** Proposed · **Date:** 2026-11-05

## Context

The second brain is a core promise of erptek.net. Hermes memory is about 3.5 KB of notes per profile. Paperclip's memory and knowledge features are experimental. Odoo Knowledge is Enterprise-only. Clients need answers with citations, access control matching their groups, owners and freshness (the "labelled bins" from the site).

## Decision

Build the ERPTEK knowledge engine:

- **Storage:** PostgreSQL + pgvector with hybrid search (BM25 + vectors + a reranker).
- **Bins:** code, name, owner, freshness period and ACL groups.
- **Ingestion connectors:** Drive/SharePoint, Odoo, Confluence, file drop, email folders.
- **Content handling:** versioned documents; Vietnamese-aware chunking and embeddings, chosen by a benchmark on Vietnamese gold sets; personal-data masking.
- **Exposed as `kb-mcp`:** `search`, `get`, `cite`, `propose_update`, and `freshness_report`.

One instance runs per company: HQ, and each client cell.

## Consequences

This is our main proprietary asset and a differentiator. It needs evals (gold sets) per client. Embedding and reranker choices must be benchmarked on Vietnamese text before they are fixed.
