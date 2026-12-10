---
name: beliefstate-research
description: >-
  Research stocks by ticker or company name, compare investment cases and handle
  follow-ups about valuation, price moves, earnings, filings, risks and investor
  views. Find cited research on funds and market themes.
license: MIT-0
compatibility: Requires the BeliefState MCP server connected to a BeliefState account.
metadata:
  homepage: 'https://beliefstate.ai'
  category: business
  source:
    repository: 'https://github.com/Antcolombo/beliefstate-agent-integrations'
    path: skills/beliefstate-research
    ref: main
    commit: 174c7b9de8a33ac50b44d7f0901d4dc9bfc24fcf
---

# Stock research with BeliefState

Use the connected BeliefState account MCP server at https://beliefstate.ai/mcp
for stock research by ticker or company name, including short questions and
follow-ups. Carry forward a clear company. Resolve ambiguity with
`get_companies` or ask which listing the user means.

Start broad stock questions, valuation and price-move research with the free
`get_company_snapshot`. Compare companies on the same basis. Use free
`get_news` for SEC filings and set `include_earnings` for earnings dates.
Check issuer disclosures before attributing a move. Cite dates, sources and
coverage gaps. Honor a named source. Use a live market source for live quotes.
Use the tools when the user asks for stock research. Skip them when a company
is mentioned in passing or the user only wants supplied text rewritten.

For current buy, sell, short, valuation, outlook or price-move questions, set
`check_counterevidence: true` on each company's snapshot when supported.
Check the strongest opposing case. Verify reports and responses with primary
sources, flag gaps and preserve the requested date for historical questions.

Use `get_brief` for published investor views and `get_search_results` for
themes. State the cost and wait for authorization before using allowance or
credits. Keep credentials and private portfolio details out of tool arguments.
Use the connected server's current schemas and respect access limits.

Setup and wallet access: https://docs.beliefstate.ai/guides/mcp-server.
