---
name: vestige-proof-pr
description: Verify offline Ed25519 in-toto Statement v1 DSSE Proof-Carrying Pull Requests linked to an exact git tree hash.
license: AGPL-3.0-only
metadata:
  category: development
  source:
    repository: 'https://github.com/samvallad33/vestige'
    path: skills/vestige-proof-pr
    license_path: LICENSE
    commit: 53aa15c6b08d547ea90df6eb3951987f6c4d8074
---

# Vestige Proof-Carrying Pull Requests

Replace trust in agent test claims with offline cryptographic verification bound to the exact git tree being merged.

## Prerequisites & MCP Setup

Requires Vestige `v7.2.2` (`vestige-mcp` / `vestige`) initialized with `vestige init`:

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

## Configuration Schemas

Commit both files on the base branch so pull requests cannot weaken their own gate:

`.vestige/witness.toml`:
```toml
[witness]
commands = ["cargo test --workspace", "npm test"]

# Optional JUnit report for test-count checks:
[witness.junit]
"cargo nextest run --profile ci" = "target/nextest/ci/junit.xml"
```

`.vestige/trusted-keys` (one Ed25519 `did:key` per line from `actor.key`):
```text
did:key:z6Mk...
```

## Workflow

1. Run allowlisted test commands locally through the Reflex hooks installed by `vestige init` so each run is witnessed and bound to the git tree.
2. Bundle the signed witnesses into `.vestige/proof/<tree>.intoto.jsonl` via MCP or CLI:
   - MCP: `causal_walk` with `{"action": "prove", "repoPath": "/path/to/repo", "commit": "HEAD"}`
   - CLI: `vestige prove --repo . --good main~1 --bad HEAD --test "npm test"`
3. Verify offline in GitHub Actions with least-privilege permissions and a commit-pinned Action SHA (`v1.0.1`):

```yaml
name: Proof-carrying PR
on: [pull_request]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          fetch-depth: 0
      - uses: samvallad33/proof-carrying-pr-action@c155a47829d03111e5da3b4444d94f7df9c5bdfa # v1.0.1
        with:
          strict: 'true'
```