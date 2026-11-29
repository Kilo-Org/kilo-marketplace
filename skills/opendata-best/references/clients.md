# Connect OpenData Best to your agent

Server URL: `https://ai.opendata.best/mcp` (Streamable HTTP). Clients with MCP OAuth support only
need the URL: the first connection opens a sign-in page at shop.opendata.best. Clients without
OAuth send an API key from https://shop.opendata.best/pages/account/ai as
`Authorization: Bearer <key>`; keep the key in an environment variable (`OPENDATA_API_KEY` below),
not in a chat or a committed file.

To browse the catalog with no account, use `https://ai.opendata.best/public/mcp` the same way.

## Plugin and extension packages

| Client | Install |
|---|---|
| Hermes Agent | `hermes plugins install kaneliu120/opendata-best-mcp` (portable plugin in `plugins/opendata-best`), then `hermes plugins enable opendata-best` |
| Claude Code | `claude plugin marketplace add kaneliu120/opendata-best-mcp` then `claude plugin install opendata-best@opendata-best` |
| Factory Droid | `droid plugin marketplace add kaneliu120/opendata-best-mcp` then install `opendata-best` from `/plugins` |
| Codex (CLI / desktop) | `codex plugin marketplace add kaneliu120/opendata-best-mcp`, then install `opendata-best` from `/plugins` |
| Gemini CLI | `gemini extensions install https://github.com/kaneliu120/opendata-best-mcp` |
| Antigravity | `agy plugin install https://github.com/kaneliu120/opendata-best-mcp/tree/main/plugins/opendata-best` |
| pi | `pi install npm:pi-opendata-mcp` |
| Any skills-compatible agent | `npx skills add kaneliu120/opendata-best-mcp` (installs this skill; connect the MCP server as below) |

## MCP server only

**Claude Code**
```bash
claude mcp add --transport http opendata-best https://ai.opendata.best/mcp
# or with a key:
claude mcp add --transport http opendata-best https://ai.opendata.best/mcp \
  --header "Authorization: Bearer $OPENDATA_API_KEY"
```

**Codex** (`~/.codex/config.toml`)
```toml
[mcp_servers.opendata-best]
url = "https://ai.opendata.best/mcp"
# OAuth: run `codex mcp login opendata-best`. Or use a key:
# bearer_token_env_var = "OPENDATA_API_KEY"
```

**Factory Droid**
```bash
droid mcp add opendata-best https://ai.opendata.best/mcp --type http
# or with a key:
droid mcp add opendata-best https://ai.opendata.best/mcp --type http \
  --header "Authorization: Bearer $OPENDATA_API_KEY" --no-oauth
```

**Gemini CLI** (`~/.gemini/settings.json`)
```json
{ "mcpServers": { "opendata-best": { "httpUrl": "https://ai.opendata.best/mcp" } } }
```

**GitHub Copilot in VS Code** (`.vscode/mcp.json`)
```json
{ "servers": { "opendata-best": { "type": "http", "url": "https://ai.opendata.best/mcp" } } }
```

**Kiro** (`~/.kiro/settings/mcp.json` or `.kiro/settings/mcp.json`)
```json
{ "mcpServers": { "opendata-best": {
    "url": "https://ai.opendata.best/mcp",
    "headers": { "Authorization": "Bearer ${OPENDATA_API_KEY}" } } } }
```
Omit `headers` to sign in with OAuth instead.

**Hermes Agent** (`~/.hermes/config.yaml`)
```yaml
mcp_servers:
  opendata-best:
    url: https://ai.opendata.best/mcp
    auth: oauth
    # or: headers: { Authorization: "Bearer ${OPENDATA_API_KEY}" }
```

**OpenClaw**
```bash
openclaw mcp add opendata-best --url https://ai.opendata.best/mcp --transport streamable-http
openclaw mcp login opendata-best
```

**OpenCode**
```bash
opencode mcp add opendata-best --global --url https://ai.opendata.best/mcp
```

**pi**
```bash
pi mcp add opendata-best --url https://ai.opendata.best/mcp --bearer-token-env-var OPENDATA_API_KEY
```

**Zed** (`settings.json`)
```json
{ "context_servers": { "opendata-best": { "url": "https://ai.opendata.best/mcp" } } }
```
Without an `Authorization` header Zed runs the MCP OAuth sign-in.

**Goose**: `goose configure` → Add Extension → Remote Extension (Streamable HTTP) →
URL `https://ai.opendata.best/mcp`.

**Command Code**
```bash
cmd mcp add --transport http opendata-best https://ai.opendata.best/mcp \
  --header "x-api-key: $OPENDATA_API_KEY"
```

**Windsurf, Cline, Roo Code, Kilo Code, Amp and other MCP clients**: add a remote (Streamable
HTTP) server named `opendata-best` with the URL `https://ai.opendata.best/mcp`, and either use the
client's OAuth sign-in or add the header `Authorization: Bearer <your key>`.
