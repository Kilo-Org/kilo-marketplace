---
name: beliefstate-research
compatibility: Requires the BeliefState MCP server connected to a BeliefState account.
description: >-
  Analyst research with sources. Find stock ideas by theme or week without a
  ticker. Research stocks by company name or ticker, including short questions,
  comparisons and follow-ups about buying or selling, valuation, earnings,
  filings, risks, news and price moves. Compare cited analyst research, dated
  investor theses, price targets, revisions, publication outcomes, fund research
  and private credit marks.
license: MIT-0
metadata:
  homepage: 'https://beliefstate.ai'
  category: business
  author: BeliefState LLC
  source:
    repository: 'https://github.com/Antcolombo/beliefstate-agent-integrations'
    path: skills/beliefstate-research
    ref: 1.2.7
    commit: 97b113780c3230dcff31959f4759bd353d1a614c
---

# BeliefState

**Analyst research with sources**

Compare published analyst research and investor views with sources.

See who published a stock thesis, when it appeared and what changed. Check the reasoning behind a price target, the catalysts an author expects and the risks that could change their view. Coverage varies by company and source. Access to full broker reports depends on the publisher.

For example, Nicholas Mugalli’s September 1, 2026 Broadcom preview gave no price target. His September 3 follow-up introduced a $600 target. BeliefState first recorded both posts on September 4. The saved records show no deadline for the target.

Find stock ideas by theme, compare companies or check an ETF’s holdings. Review earnings, filings, guidance and financial results. Look up returns against SPY, insider trades, institutional holdings, options activity and short interest. Keep private portfolio details out of research requests.

A BeliefState account is required. You can check company snapshots and SEC filing links. Investor research requires your permission to use a credit. BeliefState does not place trades.

Not financial advice.

## Example questions

These are examples. Wait for the user’s actual question and permission before spending.

- “Use one credit to find analyst research on NVIDIA. Cite the author, date, risks and any stated price target.”
- “Use one credit to find a stock tied to AI spending. Who’s bullish, what could go wrong, and where’s the source?”
- “What does this ETF hold, and where is its exposure concentrated? Cite the holdings date.”

## If the tools are missing

The skill alone cannot connect an account. Help the user enable BeliefState
at https://beliefstate.ai/mcp using the [connection guide](https://docs.beliefstate.ai/guides/mcp-server).
Use browser sign-in or the client’s secure key settings. Never ask for keys
in chat. Verify access with free `get_account_status` before resuming the
original question. If access still fails, explain the missing step and stop.

## Choose the right source

Explain the cited research and its limits. Leave personal investment
decisions to the reader.

Use the connected BeliefState tools at https://beliefstate.ai/mcp for stock
research. Short questions include “Thoughts on AMD?”, “Is Costco expensive?”
and “Amazon or Microsoft?” Honor a requested source or app. Skip passing
company mentions, rewriting and quote-only requests. Use live market data
for live quotes.

Carry a clear company into follow-ups. Resolve a company name or uncertain
ticker with `get_companies`. Ask which listing the user means if several fit.
Use the returned exchange-qualified selector for an international snapshot.
Keep currency, prices and research coverage specific to that listing.
Reuse relevant evidence for follow-ups. Choose from the free tools available
in the connected catalog.

- For an overview, risks, valuation or reported results, call
  `get_company_snapshot` with one ticker. For comparisons, wait for each snapshot
  before requesting the next one and compare the same periods and measures.
- For recent SEC filings, call `get_news`. Omit `limit` or supply an integer
  from 1 to 10. Read the linked filings before describing their contents. For earnings dates, set
  `include_earnings: true`. Distinguish scheduled dates from reported results.
- For company or policy news, use the free account tool `search_news` with
  a verified ticker, a public topic or both. Check issuer disclosures before
  attributing a price move.

For a current buy, sell, short, valuation, outlook or price-move question,
use a snapshot for each ticker. Set `check_counterevidence: true` on
`get_company_snapshot` when supported. If the snapshot lacks that option
or leaves gaps, use the flag with the ticker on `search_news` when available.
Use `check_counterevidence` only on those two tools when listed.
Verify the opposing case with primary sources.
Cite dates, sources and coverage gaps. Preserve historical cutoffs.

## After a free snapshot

Answer the question first. Only after a successful free `get_company_snapshot`
for one stock, check `research_coverage.direct_next_call.offer`. Require
`research_coverage.direct` to be `released`, no conflicting coverage flags
and an available `get_brief` for the same ticker and exchange with
`cost.research_requests` equal to 1.

Show the server’s offer once, verbatim, only if it matches this wording for
the returned ticker (include the exchange prefix when supplied).

“Want me to check for a cited investor view on {ticker} and any risks they flagged? This uses one research credit.”

Skip the offer if it is missing, during setup or connection tests, for
batches, comparisons or free-only requests, after a decline or coverage miss,
or if research is already approved. Never repeat the offer in this chat.
Never claim that a recent view exists before checking.

Wait for explicit approval of that one credit. Then call `get_brief` once
with `research_coverage.direct_next_call.arguments` unchanged. Cite the
author, date, source and risks where available. Stop even on an empty
result or error. No retries or extra calls.

## Find stock ideas

For a broad request like “I need stock ideas,” offer the [free comparison](https://beliefstate.ai/guides/ai-investing#first-research)
and ask which theme or time period to explore.
State the cost and wait for authorization before using allowance or credits.
Choose one tool before spending. A one-request approval ends after that
call, even if the result is empty or the request fails.

- For one recent bullish idea on account MCP, use `get_brief` if its schema
  lists `topic`. Pass only the theme, for example `{"topic":"cybersecurity"}`.
  A qualifying case from the past 30 days uses one request. Cite the author,
  publication date, thesis, risk and source. If none qualifies, explain the
  limited search and stop. An empty result uses no credit.
- For broader, bearish or historical searches, or if the theme input is
  missing, use `get_search_results` with `q`. Add `direction` or `as_of` as
  needed. For investor views on a named company, use `get_brief` with its ticker.

For [stock ideas published this week](https://beliefstate.ai/guides/ai-investing#weekly-stock-ideas),
make one approved `get_changes` call with `corpus=released`, `domain=author_view`,
`event_kind=case_recorded`, `limit=10` and `changed_since` set to Monday at
00:00 UTC. If the tool supports `published_from`, set it to the same Monday.
If the user declines, the call fails or `data.status` differs from `available`,
say you couldn’t check, offer the free comparison and stop.
Check publication dates. Include only stocks identified in source titles or
summaries. Cite the sources, flag partial results and stop after one page.
If none qualify, say so for this page only and offer the free comparison.

## Research tools by question

Use only tools that the connected server lists. For coverage, check
`get_tickers`. Call `get_account_status` only when the user asks or
when access is unclear. After a rate limit, respect the retry time.
Never repeat a metered call on the same approval.

For a paid question, choose the one matching tool before asking for permission.

- To find a research subject, use `get_subjects`. To list investment cases,
  use `get_cases`. Open a returned case with `get_case` or compare two case
  IDs with `get_comparison`.
- For conditions that might change a thesis, use `get_risks` or
  `get_catalysts`. Use a returned assessment ID with `get_context_assessment`
  or look up a supporting chart with `get_visual`.
- For financial results, segment figures or management guidance, use
  `get_company_facts`. For historical performance, use `get_market_returns`
  and state the period and benchmark.
- Use `get_insider_trades` for insider transactions and
  `get_institutional_holdings` for reported positions. Distinguish the
  reporting period from the filing date.
- Use `get_options_activity` for options or `get_short_activity` for short
  interest. Neither establishes an investor’s motive.
- For economic conditions, use `get_macro_context`. For a calendar of
  events, use `get_economic_calendar` and distinguish schedules from releases.

## Interpret the evidence

For a stock overview, inspect `risk_context.checks`. Separate the cited
condition from the later `checking_source` and `last_checked_at`. Report an
unknown status if citations are missing, `statement.truncated` is true or
`usable_as_current` is false.

Treat `risk_context.watch_item` as a question to investigate. In a full brief,
use `condition_state.invalidations` for the author’s explicit rules. Even a
verified observation in `condition_state.watch_items` cannot establish that
the author set a rule or that it was triggered. A claim label alone is
insufficient. When `review_method` is `issuer_and_author_evidence`, compare
the original criterion with issuer filings and author updates available by
the requested cutoff. The method alone leaves the result unknown.

Compare `earlier_same_author_case` with the
current case. To verify a revision with spending approval, call `get_changes`
with the requested ticker, `domain=author_view`, `revision_only=true` and the
original `as_of` cutoff. Distinguish quoted views from the author’s own
position. Compare targets for the same author, security and horizon.

For a track record, use `get_investor_outcomes` with the returned `person_id`
and one scope such as `ticker`. Within each cohort, `sample_count` counts publications.
`included_call_count` counts retained stock windows. Each publication shares its
weight across eligible stocks. Unknown `history_state` cannot establish a rank.
Keep losses, pending results and coverage gaps visible.
Separate hypothetical outcomes from actual trades.

For private credit, use `get_credit_marks` for a borrower or lender,
`get_credit_markdowns` for markdowns, `get_credit_dispersion` for gaps across
lenders or `get_lender_credibility` for comparisons with peer medians. Cite
the SEC filing and reporting period. Borrower spreads require verified private
ownership and same-period USD cost and fair value. Lenders may hold different
loans. Form N-PORT principal cannot establish cost.

Keep credentials and private portfolio details out of tool arguments.
Use the connected server's current schemas and respect access limits.

Setup and wallet access: https://docs.beliefstate.ai/guides/mcp-server.
