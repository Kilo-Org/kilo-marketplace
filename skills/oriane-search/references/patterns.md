# Oriane Query Patterns & Filters

Authoritative schemas: MCP `tools/list` and `https://connect.oriane.xyz/rest/docs`.

## Grammar & Filter Reference

- **Top-level shape:** `search_contents` and `search_profiles` ALWAYS require `"operator": "and" | "or"` at the top level (sibling of `"filters"` / `"queries"`, NEVER inside `"filters"`). NEVER place top-level `"filters"` alongside `"operator": "or"`. (`acquire_*` tools take `"filters"` with no `"operator"`.)
- **Limits:** max nesting 2 levels below top; max 500 filter values total; max 10 `visualSimilarity` values; `exactMatch` >256 chars never matches.
- **Text operators:** `exactMatch` (whole field: handles, `#hashtags`), `includesExactly` (exact phrase: default for brands/names), `includesFuzzy` (all words any order: single anchor words only—avoid multi-word names), `excludesExactly`, `excludesFuzzy`. Each takes `{"values":[...],"operator":"or"|"and"}` (values OR-ed by default; multiple operators on one field AND-ed by default).
- **List & range filters:** lists are objects (`{"includes":[...],"excludes":[...]}`), never bare arrays. Numbers take `{"min":...,"max":...}`. Dates (`publishedAt`, `createdAt`, `updatedAt`) take `{"after":"2026-01-01","before":"2026-01-31"}` (inclusive; date-only starts `00:00:00Z` / ends `23:59:59.999Z`).
- **Content filter groups (`search_contents`):**
  - *Text & relations:* `title` (YouTube videos and other contents that have one; any `title` filter, even an exclusion, drops contents without a title, so give it its own `"or"` angle), `caption`, `transcript`, `onScreenText`, `hashtags`, `profileHandle`, `profileBio` (avoid in content searches), `coAuthorHandles`, `coAuthorIds`, `coAuthorPlatformIds`, `mentionHandles`, `mentionIds`, `mentionPlatformIds`.
  - *Audio:* `audioTitle`, `audioAuthor`, `audioPlatformId`, `audioCopyrighted`.
  - *Languages:* `transcriptLanguage`, `captionLanguage` (ISO 639-1, e.g. `"en"`, `"es"`, `"eu"`).
  - *Sentiment:* `transcriptSentimentPolarity` + `transcriptSentimentPolarityConfidence`, `commentsGlobalSentimentPolarity` + `commentsGlobalSentimentPolarityConfidence` (polarity `-1..1`; pair `>=0.25` / `<=-0.25` with confidence `>=0.7`).
  - *Geography:* `locationCity`, `locationProvince`, `locationCountry`, `locationCountryCode` (ISO 3166-1 alpha-2), `locationName`, `locationAddress`, `locationCompleteAddress`, `locationPlatformId`, `locationCoordinates` (bounding box: `{"includes":{"values":[{"minLatitude":48.81,"maxLatitude":48.90,"minLongitude":2.22,"maxLongitude":2.47}]}}`), plus `*Source` (`inferred` | `platform`) and `*Confidence` on city/province/country/coordinates; author profile variants `profileLocationCompleteAddress`, `profileLocationCoordinates`, `profileLocationPlatformId`.
  - *Booleans:* `hasTitle`, `hasCaption`, `hasHashtags`, `hasTranscript`, `hasOnScreenText`, `hasMediaFrames`, `hasMentions`, `hasCoAuthors`, `hasProfileEmails`, `audioCopyrighted`.
  - *Rates & metrics:* `viewsCount`, `interactionsCount`, `profileFollowersCount`, `viewsRatePerFollowers`, `engagementRatePerViews`, `engagementRatePerFollowers` (rates are percentages: `100` = 1× followers, `300` = 3×; `likesCount`/`sharesCount`/`commentsCount` are sort-only, not filters).
  - *Platform & type:* `platform` (`instagram`, `tiktok`, `youtube`), `format` (`video`, `image`, `carousel`), `platformType` (`[{"platform":"instagram","type":"image"|"carousel_album"|"reel"}]`, TikTok `video`/`photo`, YouTube `video`/`short`/`live`/`post`).
- **Profile filters (`search_profiles`):** `id`, `platformId`, `platform`, `handle`, `displayName`, `bio`, `language`, `followersCount`, `followingCount`, `postsCount`, `likesCount`, `isVerified`, `isPrivate`, `emails`, `locationCompleteAddress`, `locationCoordinates`, `locationPlatformId`, `createdAt`, `updatedAt` (`acquire_profiles` omits `displayName`, `bio`, `locationCompleteAddress`, `createdAt`, `updatedAt`).
- **Sort:** `search_contents`: `visualSimilarity`, `transcriptRelevance`, `viewsCount`, `likesCount`, `sharesCount`, `commentsCount`, `interactionsCount`, `engagementRatePerViews`, `engagementRatePerFollowers`, `viewsRatePerFollowers`, `profileFollowersCount`, `publishedAt` (default desc). `search_profiles`: `followersCount`, `createdAt`, `updatedAt`.

## Validated Query Templates

### P1 Topic (multi-angle OR, shared filters inside each angle)

```json search_contents
{
  "operator": "or",
  "queries": [
    {"name": "spoken", "operator": "and", "filters": {
      "viewsCount": {"min": 10000}, "viewsRatePerFollowers": {"min": 100},
      "transcript": {"includesExactly": {"values": ["nicotine patch", "Nicoderm", "Nicorette patch"]}}}},
    {"name": "on_screen", "operator": "and", "filters": {
      "viewsCount": {"min": 10000}, "viewsRatePerFollowers": {"min": 100},
      "onScreenText": {"includesExactly": {"values": ["nicotine patch", "NicoDerm CQ"]}}}},
    {"name": "caption", "operator": "and", "filters": {
      "viewsCount": {"min": 10000}, "viewsRatePerFollowers": {"min": 100},
      "caption": {"includesExactly": {"values": ["nicotine patch", "nicotinepatch", "NicoDerm"]}, "excludesFuzzy": {"values": ["giveaway"]}}}},
    {"name": "hashtags", "operator": "and", "filters": {
      "viewsCount": {"min": 10000}, "viewsRatePerFollowers": {"min": 100},
      "hashtags": {"exactMatch": {"values": ["#nicotinepatch", "#nicotinepatches"]}}}}
  ],
  "projection": "default", "limit": 10, "sort": [{"by": "viewsRatePerFollowers", "direction": "desc"}]
}
```

### P2/P3 Named entity or Brand + Product (gated, official accounts excluded)

```json search_contents
{
  "operator": "or",
  "queries": [
    {"name": "spoken", "operator": "and",
     "filters": {"profileHandle": {"excludesExactly": {"values": ["netflix", "netflixfr"]}}},
     "queries": [
       {"operator": "and", "filters": {"transcript": {"includesExactly": {"values": ["Severance"]}}}},
       {"operator": "and", "filters": {"transcript": {"includesExactly": {"values": ["Ben Stiller", "Adam Scott"]}}}}
     ]},
    {"name": "caption", "operator": "and",
     "filters": {"profileHandle": {"excludesExactly": {"values": ["netflix", "netflixfr"]}}},
     "queries": [
       {"operator": "and", "filters": {"caption": {"includesExactly": {"values": ["Severance"]}}}},
       {"operator": "and", "filters": {"caption": {"includesExactly": {"values": ["Ben Stiller", "Adam Scott"]}}}}
     ]}
  ],
  "projection": "default", "limit": 10, "sort": [{"by": "viewsCount", "direction": "desc"}]
}
```

### P4 Account corpus (resolve profile first, then owner OR co-author)

```json search_profiles
{"operator": "and", "filters": {"handle": {"exactMatch": {"values": ["glossier"]}}, "platform": {"includes": ["tiktok"]}}, "projection": "basic", "limit": 5}
```

```json search_contents
{
  "operator": "or",
  "queries": [
    {"name": "owner", "operator": "and", "filters": {"profileId": {"includes": ["<profileId>"]}}},
    {"name": "coauthor", "operator": "and", "filters": {"coAuthorHandles": {"exactMatch": {"values": ["glossier"]}}}}
  ],
  "projection": "basic", "limit": 10, "sort": [{"by": "publishedAt", "direction": "desc"}]
}
```

### P5 Single post lookup

```json search_contents
{"operator": "and", "filters": {"platformId": {"includes": [{"platform": "instagram", "platformId": "C8kF3a2pLz0"}]}}, "limit": 1, "projection": "default"}
```

### P6 Shadow reach (spoken AND NOT written in caption or on-screen text)

```json search_contents
{
  "operator": "and",
  "filters": {
    "transcript": {"includesExactly": {"values": ["Disney Plus"]}},
    "caption": {"excludesExactly": {"values": ["Disney+", "DisneyPlus", "Disney Plus"]}},
    "onScreenText": {"excludesExactly": {"values": ["Disney+", "Disney Plus"]}}
  },
  "projection": "default", "limit": 10, "sort": [{"by": "viewsCount", "direction": "desc"}]
}
```

### P7/P8 Physical thing / Thing in a place (vision + text angles, both concepts AND-ed)

Create asset first (`create_asset`: `{"type":"text","text":"cooked burger"}` or `{"type":"image","image":{"type":"url","url":"https://..."}}`):

```json search_contents
{
  "operator": "or",
  "queries": [
    {"name": "vision", "operator": "and",
     "filters": {"visualSimilarity": {"includes": {"values": [{"assetId": "<assetId>", "minScore": 0.7}]}}},
     "queries": [{"operator": "or", "filters": {"locationCity": {"includesExactly": {"values": ["London"]}}, "caption": {"includesExactly": {"values": ["London", "Londres"]}}}}]},
    {"name": "location", "operator": "and",
     "filters": {"locationCity": {"includesExactly": {"values": ["London"]}}},
     "queries": [{"operator": "or", "filters": {"caption": {"includesExactly": {"values": ["pizza", "pizzeria"]}}, "transcript": {"includesExactly": {"values": ["pizza", "pizzeria"]}}}}]},
    {"name": "spoken", "operator": "and", "queries": [
      {"operator": "and", "filters": {"transcript": {"includesExactly": {"values": ["pizza", "pizzeria"]}}}},
      {"operator": "and", "filters": {"transcript": {"includesExactly": {"values": ["London"]}}}}]},
    {"name": "caption", "operator": "and", "queries": [
      {"operator": "and", "filters": {"caption": {"includesExactly": {"values": ["pizza", "pizzeria"]}}}},
      {"operator": "and", "filters": {"caption": {"includesExactly": {"values": ["London", "Londres"]}}}}]},
    {"name": "hashtags", "operator": "and", "filters": {"hashtags": {"exactMatch": {"values": ["#londonpizza", "#pizzalondon"]}}}}
  ],
  "projection": "basic", "limit": 10, "sort": [{"by": "visualSimilarity", "direction": "desc"}]
}
```

### P9/P10 Discovery or constraints-only

```json search_contents
{
  "operator": "and",
  "filters": {"transcriptLanguage": {"includes": ["eu"]}, "viewsCount": {"min": 200000}},
  "projection": "basic", "limit": 10, "sort": [{"by": "viewsCount", "direction": "desc"}]
}
```
