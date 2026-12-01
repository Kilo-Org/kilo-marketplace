---
name: crossly-setup
description: 'Connect an AI agent to a Crossly store and get its marketplaces ready to sell. Add the hosted Crossly MCP server (https://crossly.net/mcp, OAuth sign-in) or the local npx @crossly/mcp server with a personal access token, confirm the connection, then check which marketplaces (eBay, Poshmark, Mercari, Depop, Etsy and more) are connected, healthy or need a fresh sign-in, and walk the seller through connecting the missing ones. Use when a seller is setting up Crossly in an agent for the first time, when Crossly tools are missing or return 401, or when asked which marketplaces are connected.'
metadata:
  category: business
  author: crossly-dev
  source:
    repository: 'https://github.com/crossly-dev/crossly-skills'
    path: skills/crossly-setup
    ref: main
    commit: e2b900d1f56b15f02f2208fc555dddaa73c4401c
---

# Set up Crossly and connect marketplaces

Crossly (https://crossly.net) lists one inventory on many marketplaces. This skill gets the Crossly tools working in
the agent, then makes sure the seller's marketplace accounts are connected and healthy.

## 1. Add the Crossly MCP server

If the Crossly tools (for example `get_me`) are already available, skip to step 2.

**Hosted (recommended).** Add a remote MCP server named `crossly` with the URL `https://crossly.net/mcp`
(Streamable HTTP). The client opens a browser to sign in to Crossly with OAuth; nothing to paste.

```json
{ "mcpServers": { "crossly": { "url": "https://crossly.net/mcp" } } }
```

**Local (stdio).** For clients without remote MCP support, run the npm package with a personal access token:

```json
{
  "mcpServers": {
    "crossly": { "command": "npx", "args": ["-y", "@crossly/mcp"], "env": { "CROSSLY_PAT": "<token>" } }
  }
}
```

Mint the token at https://crossly.net/settings/api/tokens/new with only the scopes the agent needs. Never write a
real token into a file that gets committed. Clients that send custom headers can also use the hosted URL with
`Authorization: Bearer <token>`.

No account yet? Sign up free at https://crossly.net/register. Full guide: https://crossly.net/docs/mcp-agent

## 2. Confirm the connection

Call `get_me`. It returns the signed-in seller and store. A 401 means the sign-in expired or the token was revoked:
reconnect the server (hosted) or mint a new token (local). A 403 that names a scope means the token lacks that scope.

## 3. Check the marketplaces

1. `get_connections_health` lists every marketplace account with how it signs in (OAuth or browser session), when
   Crossly last saw it work and an expiry forecast. Start with this one.
2. `list_platform_accounts` shows the session-based accounts (Poshmark, Mercari, Depop, Facebook, Grailed, Vinted,
   Whatnot, Vestiaire, OfferUp, Curtsy), one row per account slot.
3. `list_connections` shows the OAuth/API marketplaces (eBay, Etsy, Shopify, Amazon, Walmart and others).

Summarize as a short table: marketplace, account, status (working, expiring soon, needs sign-in, not connected).

## 4. Connect what is missing

- **OAuth marketplaces** (eBay, Etsy, Shopify, Amazon, Walmart...): call `oauth_init_url` with the platform and give
  the seller the returned link to approve in their browser. Or send them to https://crossly.net/settings/connections.
- **Session marketplaces** (Poshmark, Mercari, Depop...): the seller signs in to the marketplace in their browser with
  the Crossly browser extension or desktop app installed, and Crossly picks the session up. Then call
  `connect_platform` with the platform to revive and verify the account. If it reports that no account row exists
  yet, the extension has not synced: ask the seller to open the marketplace once with the extension enabled, then retry.
- An account that needs a sign-in is fixed the same way: sign in again on the marketplace, then `connect_platform`.

Run `get_connections_health` again and confirm each marketplace now shows as working.

## Rules

- Crossly tools act on the seller's real store and live marketplace listings. Read before you write.
- Never ask the seller to paste a marketplace password into the chat. Sign-ins happen on the marketplace or the Crossly site.
- Next steps: **crossly-crosspost-listing** to list items, **crossly-daily-sales-report** for a daily summary.
