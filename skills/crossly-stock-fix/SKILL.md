---
name: crossly-stock-fix
description: 'Find and fix inventory and stock problems in a Crossly store with the Crossly MCP tools. Items that sold but are still live on another marketplace (failed delists), stock or listing fields that disagree with a marketplace, held units that are still listed, wrong quantities after a recount, per-marketplace caps and buffers, and a source store that drifted out of sync. Shows each problem, proposes the fix, and applies only what the seller approves. Use when a seller reports an oversell or double sale, wrong stock, a listing still up after it sold, or asks to sync inventory.'
metadata:
  category: business
  author: crossly-dev
  source:
    repository: 'https://github.com/crossly-dev/crossly-skills'
    path: skills/crossly-stock-fix
    ref: main
    commit: e2b900d1f56b15f02f2208fc555dddaa73c4401c
---

# Inventory sync and stock fixes

Needs the Crossly MCP server (see **crossly-setup**). Fixes change what buyers can order, so show each change and get
approval first. Work from the most urgent problem down.

## 1. Sold but still live (double-sale risk)

`list_delist_outcomes` filtered to failed lists recent sales where the item is still live on another marketplace,
with the error per marketplace. Explain each error (often an expired marketplace sign-in, see **crossly-setup**) and,
once approved, call `retry_delist_outcome` with the sale id and marketplace. A result saying it is already delisted
means nothing is left to do.

## 2. Marketplace drift

For a listing the seller names, `listing_list_discrepancies` shows fields where Crossly and the marketplace disagree:
quantity, price, title, condition, category, brand or size. Resolve each with `listing_resolve_discrepancy`, using an
action that matches the row's source: accept the marketplace's value, push Crossly's value, sync from the master
item, relist, or dismiss. Recommend one and say why.

## 3. Held units still listed

`list_inventory_hold_issues` finds items whose units are all held (for a program or an order) while a marketplace
listing is still live, and similar ledger problems. Propose delisting or releasing the hold, as the seller prefers.

## 4. Correct the counts

- One item: `adjust_stock` with either a signed change or the count to end at, plus a reason that matches the
  direction (received, found or returned for increases; damaged, lost and similar for decreases).
- Many items: `bulk_set_inventory_quantity` (one value for all, or a value per item).
- After a physical recount, show the before and after per item before saving. `list_stock_adjustments` shows the
  history when the seller asks why a number changed.

Crossly pushes the new available quantity to every linked marketplace that supports quantity.

## 5. Per-marketplace limits

If one marketplace should show fewer units (a cap or a safety buffer), or should never receive quantity updates, read
`get_channel_account_settings` and change it with `set_channel_account_settings` after approval.

## 6. Source store out of sync

If inventory comes from a source store (for example Shopify), `list_source_sync` shows its status and last run, and
`sync_source_now` re-reads the whole catalogue and applies every change. Run it only when the seller asks.

## Report

List what was fixed, what was left as is, and anything that still needs the seller (a marketplace sign-in, or a
decision on a discrepancy).
