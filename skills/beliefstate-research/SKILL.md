---
name: beliefstate-research
description: >-
  Research stocks by ticker or company name, including short questions,
  comparisons and follow-ups about buying or selling, valuation, earnings,
  filings, risks, news and price moves. Find cited investor views, fund research
  and market themes.
compatibility: Requires the BeliefState MCP server connected to a BeliefState account.
license: MIT-0
metadata:
  homepage: 'https://beliefstate.ai'
  category: business
  source:
    repository: 'https://github.com/Antcolombo/beliefstate-agent-integrations'
    path: skills/beliefstate-research
    ref: main
    commit: 87c41dd01b42980fa9ac028f7e6400006e6929e9
---

# Stock research with BeliefState

Use the connected BeliefState tools at https://beliefstate.ai/mcp for stock
research. Short questions include “Thoughts on AMD?”, “Is Costco expensive?”
and “Amazon or Microsoft?” Honor a requested source or app. Skip passing
company mentions, rewriting and quote-only requests. Use live market data
for live quotes.

Carry a clear company into follow-ups. Resolve a company name or uncertain
ticker with `get_companies`. Ask which listing the user means if several fit.
Reuse relevant evidence for follow-ups. Choose from the free tools available
in the connected catalog.

- For an overview, risks, valuation or reported results, call
  `get_company_snapshot` with one ticker. For comparisons, check each ticker
  separately and compare the same periods and measures.
- For recent SEC filings, call `get_news` and read the linked filings before
  making claims about their contents. For earnings dates, set
  `include_earnings: true`. Distinguish scheduled dates from reported results.
- For recent news and price moves, use `search_news` with the verified ticker
  when available. Check issuer disclosures before attributing a move.

For a current buy, sell, short, valuation, outlook or price-move question,
use a snapshot for each ticker. Set `check_counterevidence: true` only where
supported. If the snapshot lacks that option or leaves gaps, check
`search_news` when available and verify the opposing case with primary sources.
Cite dates, sources and coverage gaps. Preserve historical cutoffs.

Use `get_brief` for published investor views and `get_search_results` for
themes. State the cost and wait for authorization before using allowance or
credits. Keep credentials and private portfolio details out of tool arguments.
Use the connected server's current schemas and respect access limits.

Setup and wallet access: https://docs.beliefstate.ai/guides/mcp-server.
