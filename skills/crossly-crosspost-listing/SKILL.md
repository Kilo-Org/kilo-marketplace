---
name: crossly-crosspost-listing
description: 'Crosspost a Crossly listing or inventory item to more marketplaces (eBay, Poshmark, Mercari, Depop, Etsy, Grailed, Vinted, Whatnot, Shopify and more) through the Crossly MCP tools. Find the item, check which marketplaces are connected and ready, fill missing required fields, confirm with the seller, crosspost one item or a bulk selection, and report each marketplace''s result with fixes for failures. Use when a seller asks to crosspost an existing Crossly listing or inventory item, or to put it on another marketplace.'
metadata:
  category: business
  author: crossly-dev
  source:
    repository: 'https://github.com/crossly-dev/crossly-skills'
    path: skills/crossly-crosspost-listing
    license_path: LICENSE
    ref: main
    commit: 7b090f2b415fe159a1a74523b0076afddf7d6a2a
---

# Crosspost a listing

Needs the Crossly MCP server (see **crossly-setup**). Crossposting puts real listings in front of buyers, so confirm
before publishing.

## 1. Find the item

This skill works on an item that is already in Crossly. It does not write a new listing from scratch.

- An existing listing: `list_listings` (search by title or SKU), or `get_listing` when the seller gave an id. Keep its
  listing id (`id`).
- An inventory item that has no listing yet: `list_inventory` or `get_inventory_item`. Keep its inventory item id. A
  listing made from an inventory item stays linked to stock, so a sale on one marketplace delists the others.

The two ids are different things and are not interchangeable.

Show the title, price, quantity, number of photos and the marketplaces it is already live on.

## 2. Pick marketplaces that can take it

1. Ask which marketplaces to add, or offer the connected ones (`get_connections_health`).
2. For existing listings, run `preflight_bulk_crosspost` with `listingIds` and the chosen `platforms`. Each row says
   whether the account is active, needs a sign-in or is not connected, whether the item is ready, and what to fix.
   The preflight takes listing ids only. An inventory item with no listing yet has nothing to preflight: check the
   accounts with `get_connections_health` and the fields in step 3 instead.
3. For anything not connected or signed out, point to **crossly-setup** instead of trying to publish.

## 3. Fill gaps

For a marketplace that reports missing fields, `get_platform_required_fields` shows what it needs (category, size,
condition, brand, department, shipping class...). Offer `listing_magic_fill` to suggest values from the title and
photos, show the suggestions, and save the ones the seller accepts with `update_listing`. Never invent a price,
brand or measurement.

## 4. Confirm and publish

State exactly what will happen, for example "List *Nike Air Max 90, size 10* at $85 on Poshmark and Depop", and wait
for a yes.

- Existing listings (one or many): `bulk_crosspost_listings` with `listingIds` (listing ids, never inventory item ids
  or marketplace listing ids) and `platforms`.
- An inventory item with no listing yet: `crosspost_listing` with `inventoryItemId` and `platforms`. It creates the
  listing and returns its listing id.

Pass an `idempotencyKey` and reuse it if the call has to be retried, so nothing is listed twice.

Publishing is asynchronous: a queued job is not a live listing yet. Check progress with `list_publish_tasks`
(`listingId`, and `state` of active, failed or done), or `get_listing` for each marketplace's status and link. Check
at most five times, waiting longer each time (about 10, 20, 40, 60 and 60 seconds), then stop and report what is
still publishing instead of waiting on it. The seller can ask for another check later.

## 5. Report

Per marketplace: live (with the link when returned), still publishing, skipped (and why), or failed with its error.
Offer to fix a failure (usually a missing field or an expired sign-in) and retry only that marketplace.
