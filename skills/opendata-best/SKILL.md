---
name: opendata-best
description: >-
  Collect or search live public web data from overseas ecommerce, real estate,
  jobs, local services and travel sites through the OpenData Shop MCP server,
  returned as structured rows. Use when the user needs product prices or
  listings (Amazon, eBay, Walmart, Shopee), property listings (Zillow,
  Rightmove, Idealista), job postings (Indeed, Glassdoor), local businesses and
  services (Google Maps places, Yelp, DoorDash, Uber Eats), hotel or rental
  prices (Booking, Airbnb, Agoda), event listings and ticket prices
  (Ticketmaster, StubHub, SeatGeek, Eventbrite), or customer reviews of
  products, businesses or apps (not code or pull request reviews), and wants a
  table rather than a web search summary. Use it to run a collection now, not to
  write scraping code or to fetch one arbitrary URL. Also use when the user asks
  how to connect opendata.best to their coding agent.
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
    commit: d61260fbaaf55b0f02584477f2033b3fbe032bd9
---

# OpenData Shop: live web data as rows

OpenData Shop is a remote MCP server that runs a collection job on a public website and returns
one row per entity (one product, one listing, one job, one review). Each call reaches the live site,
so results are current. Billing is per delivered row from the user's prepaid OpenData balance.

- Main server (sign-in or API key): `https://ai.opendata.best/mcp`
- Free catalog browsing, no account: `https://ai.opendata.best/public/mcp`
- API keys: https://shop.opendata.best/pages/account/ai
- Balance and top-ups: https://shop.opendata.best/pages/account/balance

## Check the connection first

Look for the OpenData tools in your tool list: `search_sources`, `describe_source`,
`run_extraction`, `get_job_results`, `get_account_usage` (your client may prefix them, for example
`mcp__opendata-best__run_extraction`).

- **Tools present:** go to the workflow below. If the client is connected only to the free
  `/public/mcp` endpoint, the catalog tools work but `run_extraction` and `get_account_usage` need a
  signed-in account: switch the user to `https://ai.opendata.best/mcp` (sign-in or API key) before the
  first run.
- **Tools missing:** the server is not connected in this agent. Read
  [references/clients.md](references/clients.md), give the user the one command or config block for
  their client, and stop until they have connected. Do not try to reach the API with shell `curl`
  calls as a substitute, and never ask the user to paste an API key into the chat.
- **401 / `authentication_required`:** the user has not signed in. OAuth-capable clients show a
  sign-in or "authorize" action for the server; otherwise the user creates an `odk_...` key at
  https://shop.opendata.best/pages/account/ai and puts it in the client config or the
  `OPENDATA_API_KEY` environment variable. The free `/public/mcp` endpoint can still browse the catalog.

## Workflow

1. **Find the source.** `search_sources` matches site names and categories, not the thing the user
   wants. Search `maps` (not `dentists`), `jobs`, `hotels`, `amazon`, `real estate`. Prefer one
   targeted search over browsing. An empty query returns at most 50 sources in name order, so use it
   only for an explicit catalog overview, together with a category. [references/sources.md](references/sources.md)
   is a dated snapshot by vertical for overviews; grep it for a slug rather than loading it whole.
2. **Read the endpoint.** `describe_source` with the site slug (for example `indeed-com`) returns each
   endpoint's input schema, an example call, the price per row and the row limit. Always read it
   before the first run on a site; argument names differ between sources.
3. **Run small first.** `run_extraction` with `site`, `endpoint`, `arguments` and an explicit
   `maxResults` of 5, never above the max rows that `describe_source` gives for the source. Always set
   `maxResults`. Check that the rows answer the question before asking for more.
4. **Page or wait.** A job never returns more than the `maxResults` it was started with, and the
   balance hold is taken for that many rows when it starts. If the response has `status=running` and
   a `jobId`, the job is still collecting: call `get_job_results` with that `jobId` and `offset` set
   to the number of rows you already have. It returns only rows of the same job; rows delivered for the
   first time are billed, re-reads are free. Wait a few seconds between calls and double the wait each
   time. Stop when the status is no longer `running`, when a page comes back empty or repeats the last
   one, or after 10 calls, and report the rows you have as partial. To get more rows than the job's
   `maxResults`, start a new run, which is a new billed job and needs the confirmation below.
5. **Report.** Present rows as a table or file, cite the source site, and say how many rows were
   delivered and what they cost.

Endpoints, OAuth details and how holds and charges work are in
[references/billing-and-auth.md](references/billing-and-auth.md).

## Cost and limits

- Default price is US$0.005 per delivered row; each source states its own price in
  `describe_source`. Zero-row results, failures and timeouts are never charged.
- Before the first billed run on a source in a session, tell the user the endpoint, the price per
  row from `describe_source`, the `maxResults` you will send and the most it can cost
  (`maxResults × price`), and wait for a yes, unless the user already gave the number of rows or a
  budget that covers it.
- Keep a running total of rows and cost across runs, pages, repeats and sources in the session. Ask
  again before the running total would pass about 100 rows or US$0.50, or the budget the user gave.
- `maxResults` caps the rows and the charge of one job.
- `get_account_usage` shows the OpenData balance, held amount and rows delivered in the last 24 hours.
  Call it when a run fails for balance reasons or when the user asks about spend.
- Per-account safety limits: at most 3 concurrent jobs and 2,000 delivered or reserved rows per
  24 hours across all sources.

## Good use

- Use it for public, commercial information: products, prices, listings, availability, ratings,
  business directory entries, job postings, events.
- Do not use it to build profiles of private individuals, to harvest personal contact details, for
  spam or harassment, or to resell raw tables.
- Some sources return people or contact fields (caregiver profiles, agent directories, business
  phone numbers, neighborhood listings). Keep only business or professional contact fields, and only
  when that directory lookup is what the user asked for. Drop personal emails and phone numbers and
  private individuals' profiles from the output, and do not export such fields in bulk for outreach. The acceptable-use policy is at
  https://shop.opendata.best/pages/acceptable-use.
- For a general question that a web search answers well, a web search is cheaper. Use OpenData
  when the user needs many structured rows, fields to compare, or data a search engine does not show.

## Examples

- "Top 10 Amazon results for 'standing desk' in the US, with price and rating" →
  `search_sources("amazon")` → `describe_source("amazon-com")` → `run_extraction` on `search`
  with `maxResults: 10`.
- "Data engineer jobs in Berlin from Indeed" → `describe_source("indeed-com")` → run `search` with
  the query and location fields it documents and `maxResults: 5`.
- "Compare Bangkok hotel prices next weekend on Agoda and Booking" → run each source with the same
  dates and `maxResults: 10`, then merge by hotel name.
