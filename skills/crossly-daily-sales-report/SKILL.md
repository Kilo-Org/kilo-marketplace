---
name: crossly-daily-sales-report
description: 'Produce a short daily (or weekly or monthly) sales report for a Crossly store using the Crossly MCP tools. Today''s checklist (orders to ship, unread messages, drafts, stale listings), sales, revenue, fees and net profit for the period, the split by marketplace, the trend, and anything that needs a decision such as failed delists after a sale or orders waiting to ship. Read-only. Use when a seller asks how sales went, for a daily summary or morning report, or what needs attention today.'
metadata:
  category: business
  author: crossly-dev
  source:
    repository: 'https://github.com/crossly-dev/crossly-skills'
    path: skills/crossly-daily-sales-report
    license_path: LICENSE
    ref: main
    commit: 7b090f2b415fe159a1a74523b0076afddf7d6a2a
---

# Daily sales report

Needs the Crossly MCP server (see **crossly-setup**). Everything here is read-only.

## 1. Pick the period

Default to today plus the last 7 days for context. Pass the seller's time zone as `tz` (an IANA name such as
America/New_York) so "today" matches their calendar.

The analytics tools take `days`: calendar days back, today included, up to 365. Turn the period into one `days` value:

- "Last 7 days", "last 30 days": 7, 30.
- "This week", "this month", "this year": the days elapsed since the period started in the seller's time zone, today
  included. On the 26th, "this month" is 26, not 30, so the report never counts days from the month before. `days`
  stops at 365: on the last day of a leap year, "this year" is 365 and the report says January 1 is left out.
- A period that ended (last month, a past date range) cannot be asked for with `days` alone. Say so, and offer the
  closest rolling window, named as what it is ("the last 30 days").

Use the same `days` and `tz` in every analytics call below, and name the exact window in the report.

## 2. Gather

- `get_analytics_today`: the checklist (orders to ship, unread messages, listings stale enough to relist, drafts
  waiting) and the activity streak.
- `get_analytics_summary` with `days`: sales count, revenue and marketplace fees in dollars, net profit in cents.
  Use these totals; never add up `list_sales` pages yourself.
- `get_analytics_by_platform` with the same `days` and `tz`: which marketplaces sold.
- `get_analytics_timeseries` with the same `days` and `tz`: the day-by-day trend (best and slowest day).
- `list_orders` filtered to pending: what still has to ship, oldest first.
- `list_delist_outcomes` filtered to failed: sales where the item is still live on another marketplace. These risk a
  double sale and go first in the report.
- Open offers: `list_crossly_offers` with status pending (storefront offers), and `list_conversations` with the
  needs_reply filter (marketplace threads waiting on the seller). Only the threads with `hasOffer` true and an
  `offerStatus` that is still pending are open offers; the rest are messages and belong with the unread messages.
  Count them for the report. Do not answer any here.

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
