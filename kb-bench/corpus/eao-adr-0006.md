---
id: eao-adr-0006
title: "ADR-0006: Jira is the delivery record, Paperclip the agent execution queue"
source_url: https://erptek.atlassian.net/wiki/spaces/E/pages/21332038
lang: en
bin: PRJ-02
---

**Status:** Proposed · **Date:** 2026-11-05

## Context

ERPTEK already manages delivery in Jira and Confluence (WUAM, HP, ESTY, WFXPPC, EAO). Clients and owners read Jira and Confluence. Paperclip has its own issues, and a Jira on-ramp is only planned upstream.

## Decision

- Jira stays the system of record for scope, status and client-facing reporting.
- A Paperclip issue is the agent's working copy of one Jira story: its title starts with the Jira key, and it holds the brief, runs, costs and artifacts.
- A small sync routine (the Jira clerk) mirrors start, review and done back to Jira, with the commit and PR link.
- Humans plan in Jira. Agents execute in Paperclip.

## Consequences

One extra integration to build and maintain (EAO delivery factory epic). Revisit if the upstream Jira on-ramp ships.
