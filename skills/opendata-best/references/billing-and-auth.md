# Authentication, billing and endpoints

## Endpoints

| Endpoint | Auth | Tools |
|---|---|---|
| `https://ai.opendata.best/mcp` | OAuth 2.1 sign-in or API key | `search_sources`, `describe_source`, `run_extraction`, `get_job_results`, `get_account_usage` across all current sources |
| `https://ai.opendata.best/public/mcp` | none | the same tool names for catalog browsing without an account; collection runs need a signed-in account |
| `https://ai.opendata.best/pack/<vertical>/mcp` | OAuth or API key | one concrete tool per endpoint for a single vertical (`GET https://ai.opendata.best/packs` lists them) |
| `https://ai.opendata.best/s/<site>/mcp` | OAuth or API key | concrete tools of one source, for clients that prefer a small fixed tool set |

All endpoints speak MCP over Streamable HTTP and are stateless (no session affinity).

## Authentication

- **OAuth 2.1 (recommended).** Authorization code with PKCE (S256) and dynamic client registration,
  scopes `ai:extract` and `ai:read`. Discovery starts from the `WWW-Authenticate` header of a 401
  on `/mcp` (`/.well-known/oauth-protected-resource/mcp`). Clients that support MCP OAuth just need
  the URL; the user signs in at shop.opendata.best and approves access.
- **API key.** Create an `odk_...` key at https://shop.opendata.best/pages/account/ai. Send it as
  `Authorization: Bearer odk_...` (or `x-api-key: odk_...`). Keep it in an environment variable
  such as `OPENDATA_API_KEY` or the client's secret store, never in a chat message or a committed file.

## Billing

- Rows are priced per source in micro-USD; the default is 5000 (US$0.005) per row.
- On dispatch the service holds `rows × price` from the OpenData balance; it captures only rows actually
  delivered and releases the rest when the job ends.
- Never charged: zero-row results, collection failures, upstream timeouts, re-reads of rows already
  delivered.
- New accounts can claim a US$1 free credit once on the Balance page (verified email needed).
  Top up at https://shop.opendata.best/pages/account/balance. The same balance also pays for shop orders.
- Safety limits per account: 3 concurrent jobs, 2,000 delivered or reserved rows per 24 hours.
