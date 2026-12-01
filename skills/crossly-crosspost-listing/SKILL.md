---
name: crossly-crosspost-listing
description: 'Crosspost a Crossly listing or inventory item to more marketplaces (eBay, Poshmark, Mercari, Depop, Etsy, Grailed, Vinted, Whatnot, Shopify and more) through the Crossly MCP tools. Find the item, check which marketplaces are connected and ready, fill missing required fields, confirm with the seller, crosspost one item or a bulk selection, and report each marketplace''s result with fixes for failures. Use when a seller asks to list, crosspost, or put an item on another marketplace.'
metadata:
  category: business
  author: crossly-dev
  source:
    repository: 'https://github.com/crossly-dev/crossly-skills'
    path: skills/crossly-crosspost-listing
    ref: main
    commit: e2b900d1f56b15f02f2208fc555dddaa73c4401c
---

# Crosspost a listing

Needs the Crossly MCP server (see **crossly-setup**). Crossposting puts real listings in front of buyers, so confirm
before publishing.

## 1. Find the item

- From a listing: `list_listings` (search by title or SKU), or `get_listing` when the seller gave an id.
- From inventory: `list_inventory` or `get_inventory_item`. Prefer crossposting by inventory item id: the listing stays
  linked to stock, so a sale on one marketplace delists the others.

Show the title, price, quantity, number of photos and the marketplaces it is already live on.

## 2. Pick marketplaces that can take it

1. Ask which marketplaces to add, or offer the connected ones (`get_connections_health`).
2. Run `list_bulk_crosspost_preflight` for the listing(s) and the chosen marketplaces. Each row says whether the
   account is active, needs a sign-in or is not connected, whether the item is ready, and what to fix.
3. For anything not connected or signed out, point to **crossly-setup** instead of trying to publish.

## 3. Fill gaps

For a marketplace that reports missing fields, `get_platform_required_fields` shows what it needs (category, size,
condition, brand, department, shipping class...). Offer `listing_magic_fill` to suggest values from the title and
photos, show the suggestions, and save the ones the seller accepts with `update_listing`. Never invent a price,
brand or measurement.

## 4. Confirm and publish

State exactly what will happen, for example "List *Nike Air Max 90, size 10* at $85 on Poshmark and Depop", and wait
for a yes.

- One item: `crosspost_listing`.
- Many items: `list_bulk_crosspost` with the listing ids and marketplaces, then poll `list_bulk_check_status` until
  every job finishes.

Publishing is asynchronous: a queued job is not a live listing yet.

## 5. Report

Per marketplace: live (with the link when returned), still publishing, skipped (and why), or failed with its error.
Offer to fix a failure (usually a missing field or an expired sign-in) and retry only that marketplace.
