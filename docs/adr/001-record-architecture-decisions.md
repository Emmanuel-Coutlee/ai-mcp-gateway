# 1. Record architecture decisions

Date: 2026-12-25

Status: Accepted

## Context
This project is a multi-tenant AI inference and MCP gateway built incrementally, one small reviewed PR at a time. Many of its important choices, such as the module layout, how quota is stored and enforced, and how failures are retried, will be made early and depended on later. Without a record, the reasoning behind those choices lives only in PR threads and memory, and is lost by the time someone needs to change them. Anyone reading this repo later, including me, cannot ask why a choice was made, so the reasoning has to be written down next to the code.

## Decision
I will use Architecture Decision Records (ADRs) to record the significant architectural decisions of this project. A decision is significant when it is hard to reverse or affects more than one module.

- ADRs live in `docs/adr/`, numbered sequentially with three digits, starting from 001.
- Each ADR follows [Michael Nygard's format](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions): Context, Decision, Consequences.
- An accepted ADR is not edited. If a decision changes, a new ADR records the change, and the old ADR's status becomes "Superseded by NNN".

## Consequences
A reader can find why a choice was made, and which options were rejected, without digging through PR history.

The folder gives a history of each decision, including the ones that were later changed.

Each significant decision costs some time to write up. The log is only useful if it stays complete: a missing ADR is misleading, because readers will assume that anything not recorded was not decided.

If I change my mind on a decision, I will write a new ADR that supersedes the old one, instead of editing it.
