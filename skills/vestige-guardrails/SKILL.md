---
name: vestige-guardrails
description: Enforce sub-millisecond Rust rules, inspect signed Operator receipts via recall, and persist repo invariants in Strata.
---

# Vestige Guardrails

Use Vestige to keep coding agents inside deterministic, local-first repository rules without cloud judges or prompt guesswork.

## When to Use This Skill

- Protecting a repository from destructive git or filesystem commands before execution
- Enforcing standing project rules and inspecting signed BLAKE3 stop receipts
- Persisting durable architectural decisions across sessions inside Strata

## Workflow

1. Check focusing state and pinned repo rules with `recall` using `handle="vst:focusing"` or exact rule handles.
2. Respect pre-execution blocks covering destructive git commands, unpinned installs, secret leaks, test tampering, and Unicode smuggling.
3. Never try to bypass a stopped command. Inspect the signed BLAKE3 stop receipt with `recall` using `handle="op-receipt-<digest>"` or `handle="op-rule-<RULE>"`, then propose a compliant alternative.
4. Persist durable project invariants with `remember`, providing `node_type`, `repo_path`, exact `files`, and `decision_why`.

## Install

```bash
npx -y vestige-mcp-server@7.2.2
uvx vestige-mcp
```
