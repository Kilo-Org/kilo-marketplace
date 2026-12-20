---
name: vestige-causal-debug
description: Trace test failures backward to exact commits with Vestige causal_walk and inspect Chesterton Fence guards before modifying protected code.
license: AGPL-3.0-only
metadata:
  category: development
  source:
    repository: 'https://github.com/samvallad33/vestige'
    path: skills/vestige-causal-debug
    license_path: LICENSE
    commit: 53aa15c6b08d547ea90df6eb3951987f6c4d8074
---

# Vestige Causal Debugging

Start debugging from recorded causal history inside Strata instead of blind guessing or speculative edits.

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

- A build breaks, test fails, or runtime error appears unexpectedly
- Modifying guarded code tied to a prior bug fix
- Recording verified root-cause fixes so future sessions do not regress

## Workflow

1. Stop making blind edits after a test failure, build break, or runtime error.
2. Call `causal_walk` with `start_points` or `from_handle` pointed at the failing test, stack frame, or memory handle, or call `recall` by exact handle.
3. When a suspect commit appears, invoke `causal_walk` with `action="prove"` for deterministic bisect verification before patching.
4. Before editing guarded code, inspect its rationale with `causal_walk` using `action="fence"`.
5. Record the verified fix with `remember` anchored to exact `files`, `repo_path`, and `decision_why`. Pass `supersedes` or `closes` to retire outdated beliefs.