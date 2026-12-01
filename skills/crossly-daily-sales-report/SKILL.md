---
name: crossly-daily-sales-report
description: 'Produce a short daily (or weekly or monthly) sales report for a Crossly store using the Crossly MCP tools. Today''s checklist (orders to ship, unread messages, drafts, stale listings), sales, revenue, fees and net profit for the period, the split by marketplace, the trend, and anything that needs a decision such as failed delists after a sale or orders waiting to ship. Read-only. Use when a seller asks how sales went, for a daily summary or morning report, or what needs attention today.'
metadata:
  category: business
  author: crossly-dev
  source:
    repository: 'https://github.com/crossly-dev/crossly-skills'
    path: skills/crossly-daily-sales-report
    ref: main
    commit: e2b900d1f56b15f02f2208fc555dddaa73c4401c
---

# Daily sales report

Needs the Crossly MCP server (see **crossly-setup**). Everything here is read-only.

## 1. Pick the period

Default to today plus the last 7 days for context. Pass the seller's time zone as `tz` (an IANA name such as
America/New_York) so "today" matches their calendar. For "this month" use 30 days, for "this year" 365.

## 2. Gather

- `get_analytics_today`: the checklist (orders to ship, unread messages, listings stale enough to relist, drafts
  waiting) and the activity streak.
- `get_analytics_summary` with `days`: sales count, revenue and marketplace fees in dollars, net profit in cents.
  Use these totals; never add up `list_sales` pages yourself.
- `get_analytics_by_platform` with the same `days`: which marketplaces sold.
- `get_analytics_timeseries` for the day-by-day trend (best and slowest day).
- `list_orders` filtered to pending: what still has to ship, oldest first.
- `list_delist_outcomes` filtered to failed: sales where the item is still live on another marketplace. These risk a
  double sale and go first in the report.

## 3. Present

Keep it short and lead with what needs action:

1. **Needs attention**: failed delists, orders to ship (with ship-by dates when given), unread messages, open offers.
2. **Today**: sales, revenue, net profit.
3. **Period**: totals, average sale price, top marketplaces, best and slowest day, and the change versus the previous
   period when the numbers are available.

Each analytics tool says whether a value is in dollars or cents; convert cents before showing them.

## 4. Follow-ups

Offer next steps without doing them: retry a failed delist (**crossly-stock-fix**), answer offers
(**crossly-handle-offers**), or relist stale items. Sales numbers are private: keep them in the chat and write a
file only if the seller asks.
