# Multi-Step Playbooks & Response Nuances

## Field nuances

- **`data.aggregations`** covers every matching item, not just the page (null when no item has a value). `basic` returns views/interactions totals & averages; `default` adds likes and average engagement/views rates.
- **`viewsRatePerFollowers`**: <100% underperformed audience, 100–300% normal, 300–1000% breakout, >1000% viral beyond audience. Compare engagement rates within one platform only.
- **`media[].tags`** are accounts tagged on media, not visual labels. **`frames`** are one per scene change (frame 0 is safest thumbnail). **`popularComments`** is a sample—never compute audience shares from it; use `commentsGlobalSentimentPolarity` + `commentsGlobalSentimentPolarityConfidence >= 0.7`.
- **Location:** `location{City,Province,Country,Coordinates}` prefers confident inferred values over platform tags (check `...Source` = `inferred` vs `platform`). `profileLocation...` is the author's profile location, not filming location.
- **Errors:** `206` is a normal partial page (billed per row). `400` check `error.context`. `401` tell user to check API key settings. `402` tell user balance is insufficient (`get_wallet`). `404` invalid `assetId`. `416` offset past end (free—stop paging). `500` retry at most once, quote `metadata.requestId`.

## Playbooks

For creator scouting, brand fit, and telling creators from brands, read [creators.md](creators.md).

- **Account strategy (hooks, moodboard, benchmark):** Fetch corpus with P4 (`default`, sort `viewsCount` desc). Extract hooks from first transcript sentence (else on-screen text, else caption, ≤20 words); summarize concrete hook patterns, formats/pacing, and 5 account-specific topics grounded in real transcripts (never generic filler).
- **Single content analysis:** Fetch by `platformId` (`limit: 1`, `full`). Analyze `viewsRatePerFollowers`, likes share, comments/shares per 1K views, shot count & pacing from `frames`, hook from first `transcriptChunks` sentence, and on-screen text timing. Note if <4 frames are available.
- **Social listening & relevance screening:** Classify accounts as owned (subject + parent), media, or creator. Drop only clear coincidences (unrelated homonyms, slang); keep fan content, resale, criticism, parody, and passing mentions (never drop owned posts). Summarize themes and sentiment only after screening out noise.
- **Product proof & entity verification:** List exact candidate products/titles first (web research if needed; brand + product name, no shade), then query with P3/P2. Rank match strength by proximity across caption, transcript, and on-screen text (exact full phrase > brand within 200 chars of product > brand alone), and verify visual presence via `visualSimilarity` + `frames` when proof on screen matters.
- **Shadow reach:** Gate total reach (Step A: spoken OR written, `limit: 1`, `basic`) and shadow reach (Step B: spoken AND NOT caption AND NOT on-screen text, `limit: 1`, `basic`). Shadow share = Step B `totalViewsCount` / Step A `totalViewsCount` (if Step A `totalViewsCount` is 0 or absent, report that no shadow-reach data is available instead of dividing by zero). Read top shadow posts on `default` (or `full` for ≤3 exact moments).
- **Place ranking:** Expand city/venue names to local languages and scripts; run P8 (`basic`), shortlist to `default`. Match venues via location fields first, then caption/transcript/on-screen text; drop wrong cities and home cooking; rank by post volume, views, and independent creators (cap any single post at 50% of a venue's total views).
- **Tightening noisy results:** After reviewing top results (`caption`, `hashtags`, `matchedQueries`), drop overly broad terms, add `excludesFuzzy`/`excludesExactly` for recurring noise (giveaways, namesakes, resellers), or exclude stray IDs via `"id": {"excludes": [...]}` repeated in each angle.
