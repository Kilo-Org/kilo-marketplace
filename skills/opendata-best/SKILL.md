---
name: opendata-best
description: >-
  Collect live, structured public web data through the OpenData Shop MCP server
  (240+ sources across ecommerce, travel, jobs, real estate, food delivery,
  events, local businesses, app stores and more). Use when the user wants
  current product prices or listings from marketplaces such as Amazon, eBay,
  Walmart or Shopee; hotel and rental prices from Booking, Airbnb or Agoda; job
  postings from Indeed or Glassdoor; property listings from Zillow, Rightmove or
  Idealista; restaurants and menus from DoorDash or Uber Eats; event tickets;
  Google Maps places; or reviews, and wants the result as rows or a table rather
  than a web search summary. Also use when the user asks how to connect
  opendata.best to their coding agent.
license: MIT
metadata:
  homepage: 'https://ai.opendata.best'
  repository: 'https://github.com/kaneliu120/opendata-best-mcp'
  mcp-url: 'https://ai.opendata.best/mcp'
  category: web-automation
  source:
    repository: 'https://github.com/kaneliu120/opendata-best-mcp'
    path: plugins/opendata-best/skills/opendata-best
    license_path: LICENSE
    ref: main
    commit: ea2c67d728c71eca2501206121d3d03ba8189529
---

# OpenData Shop: live web data as rows

OpenData Shop is a remote MCP server that runs a collection job on a public website and returns
one row per entity (one product, one listing, one job, one review). Each call reaches the live site,
so results are current. Billing is per delivered row from the user's OpenData Shop balance.

- Main server (sign-in or API key): `https://ai.opendata.best/mcp`
- Free catalog browsing, no account: `https://ai.opendata.best/public/mcp`
- Account, wallet and API keys: https://shop.opendata.best

## Check the connection first

Look for the OpenData tools in your tool list: `search_sources`, `describe_source`,
`run_extraction`, `get_job_results`, `get_account_usage` (your client may prefix them, for example
`mcp__opendata-best__run_extraction`).

- **Tools present:** go to the workflow below.
- **Tools missing:** the server is not connected in this agent. Read
  [references/clients.md](references/clients.md), give the user the one command or config block for
  their client, and stop until they have connected. Do not try to reach the API with shell `curl`
  calls as a substitute, and never ask the user to paste an API key into the chat.
- **401 / `authentication_required`:** the user has not signed in. OAuth-capable clients show a
  sign-in or "authorize" action for the server; otherwise the user creates an `odk_...` key at
  https://shop.opendata.best/pages/ai and puts it in the client config or the
  `OPENDATA_API_KEY` environment variable. The free `/public/mcp` endpoint can still browse the catalog.

## Workflow

1. **Find the source.** `search_sources` matches site names and categories, not the thing the user
   wants. Search `maps` (not `dentists`), `jobs`, `hotels`, `amazon`, `real estate`. An empty query
   lists every source. [references/sources.md](references/sources.md) lists all sources by vertical
   if you want to pick one without a call.
2. **Read the endpoint.** `describe_source` with the site slug (for example `indeed-com`) returns each
   endpoint's input schema, an example call, the price per row and the row limit. Always read it
   before the first run on a site; argument names differ between sources.
3. **Run small first.** `run_extraction` with `site`, `endpoint`, `arguments` and a small
   `maxResults` (5 to 10). Check that the rows answer the question before asking for more.
4. **Page or wait.** If the response has `status=running` and a `jobId`, call `get_job_results`
   with that `jobId` (and `offset` to page). Re-reading rows you already received is free.
5. **Report.** Present rows as a table or file, cite the source site, and say how many rows were
   delivered. Mention the approximate cost when it is more than a few cents.

## Cost and limits

- Default price is US$0.005 per delivered row; each source states its own price in
  `describe_source`. Zero-row results, failures and timeouts are never charged.
- Ask the user before any run likely to exceed about 100 rows or US$0.50, and before repeating a
  large job. `maxResults` caps the rows (and the charge) of one call.
- `get_account_usage` shows the wallet balance, held amount and rows delivered in the last 24 hours.
  Call it when a run fails for balance reasons or when the user asks about spend.
- Per-account safety limits: at most 3 concurrent jobs and 2,000 delivered or reserved rows per
  24 hours across all sources.

## Good use

- Use it for public, commercial information: products, prices, listings, availability, ratings,
  business directory entries, job postings, events.
- Do not use it to build profiles of private individuals, to harvest personal contact details, for
  spam or harassment, or to resell raw tables. The acceptable-use policy is at
  https://shop.opendata.best/pages/acceptable-use.
- For a general question that a web search answers well, a web search is cheaper. Use OpenData
  when the user needs many structured rows, fields to compare, or data a search engine does not show.

## Examples

- "Top 10 Amazon results for 'standing desk' in the US, with price and rating" →
  `search_sources("amazon")` → `describe_source("amazon-com")` → `run_extraction` on `search`
  with `maxResults: 10`.
- "Data engineer jobs in Berlin from Indeed" → `describe_source("indeed-com")` → run `search` with
  the query and location fields it documents.
- "Compare Bangkok hotel prices next weekend on Agoda and Booking" → run each source with the same
  dates and `maxResults: 10`, then merge by hotel name.
