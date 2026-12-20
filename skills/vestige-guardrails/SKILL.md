---
name: vestige-guardrails
description: Enforce local Rust PreToolUse rules in milliseconds, inspect signed Operator receipts via recall, and persist repo invariants in Strata.
license: AGPL-3.0-only
metadata:
  category: development
  source:
    repository: 'https://github.com/samvallad33/vestige'
    path: skills/vestige-guardrails
    license_path: LICENSE
    commit: 53aa15c6b08d547ea90df6eb3951987f6c4d8074
---

# Vestige Guardrails

Use Vestige to keep coding agents inside deterministic, local-first repository rules without cloud judges or prompt guesswork.

## Prerequisites & MCP Setup

Requires Vestige `v7.2.2` running as a local stdio MCP server (`vestige-mcp`):

- npm: `npx -y vestige-mcp-server@7.2.2`
- PyPI / uv: `uvx vestige-mcp==7.2.2`
- Prebuilt binary: https://github.com/samvallad33/vestige/releases/tag/v7.2.2

```json
{
  "mcpServers": {
    "vestige": {
      "command": "npx",
      "args": ["-y", "vestige-mcp-server@7.2.2"]
    }
  }
}
```

## When to Use This Skill

- Protecting a repository from destructive git or filesystem commands before execution
- Enforcing standing project rules and inspecting signed BLAKE3 stop receipts
- Persisting durable architectural decisions across sessions inside Strata

## Workflow

1. Check focusing state and pinned repo rules with `recall` using `handle="vst:focusing"` or exact rule handles.
2. Respect pre-execution blocks covering destructive git commands, unpinned installs, secret leaks, test tampering, and Unicode smuggling.
3. Never try to bypass a stopped command. Inspect the signed BLAKE3 stop receipt with `recall` using `handle="op-receipt-<digest>"` or `handle="op-rule-<RULE>"`, then propose a compliant alternative.
4. Persist durable project invariants with `remember`, providing `node_type`, `repo_path`, exact `files`, and `decision_why`.