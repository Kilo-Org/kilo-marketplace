# Live and Background Acquisition

Acquisition fetches specific named contents or profiles live from Instagram, TikTok, and YouTube, then adds them to the Oriane index. Never use acquisition for topic discovery.

## When to use

1. **Index search first** (`search_contents` / `search_profiles`) — cheapest default.
2. **Live acquisition** (`acquire_contents` / `acquire_profiles`) — only when the user names targets and needs fresher metrics than the index, or posts too recent / accounts too small to be indexed.
3. **Background task** (`acquire_contents_task` / `acquire_profiles_task`) — when targets exceed live limits (>20 contents or >40 profiles) or the job can finish asynchronously.

## Targets and filters

`acquire_*` tools take `"filters"` directly with **no** top-level `"operator"`. Send **exactly one** target filter in `filters`; all other filters narrow the fetched items (see [patterns.md](patterns.md) for optional content/profile narrowing filters like `isVerified`, `isPrivate`, `followingCount`, `postsCount`, `viewsCount`, `publishedAt`):
- Contents: `id` or `platformId` (specific posts), OR `profileId`, `profilePlatformId`, or `profileHandle` (latest posts of profiles).
- Profiles: `id`, `platformId`, or `handle`.
- `handle` / `profileHandle` must omit `@` and include `platform.includes`. Each `(handle, platform)` pair counts as 1 target.

```json acquire_contents
{"filters": {"profileHandle": {"exactMatch": {"values": ["nasa"]}}, "platform": {"includes": ["instagram"]}, "format": {"includes": ["video"]}, "viewsCount": {"min": 10000}}, "projection": "basic", "limit": 10}
```

## Limits and timing

| | Live | Background task |
| --- | --- | --- |
| Content targets | 1–20 | 1–200 |
| Contents per call / profile | `limit` ≤ 50 (`basic`), ≤ 15 (`default`/`full`, default 15); `offset + limit` ≤ 100 | 1–100 matching per profile (default 20), scanned within latest 100 |
| Profile targets | 1–40 (`limit` ≤ 20) | 1–500 |
| Lookback window | 730 days | 730 days |
| Visible in search index | Contents ≤ 15 min, profiles ≤ 30 s | Same |

A live `default`/`full` content fetch can take several minutes. Results return newest-first (contents) or most-followed-first (profiles).

## Credits, tasks, and errors

- Pricing reasons: `acquire_{contents,profiles}_{basic,default,full}` per returned item (call `get_wallet_pricing` — and `get_wallet` when balance could matter — before large live or batch runs).
- Failed targets (`data.failures` with `target`, `platform`, `value`, `error: {code, message}`) are **free** — report them to the user.
- Wallet must cover `limit` upfront (for tasks: `limit` per profile target + 1 per content target, or 1 per profile target).
- **Timeout rule:** live calls debit after fetching, so a timed-out call may still bill. Never retry blindly — check the search index or use a task.
- **Task flow:** create task → get `data.taskId` → poll `get_task` (`pending`, `processing`, `successful`, `completed_with_failures`, `failed`; check `billingStatus`) → paginate results free via `get_acquired_contents` / `get_acquired_profiles`.

| Status / Code | Action |
| --- | --- |
| `400` | Fix target filter count (must be 1), missing `platform`, or `limit`/`offset` cap |
| `402` / `TASK_UNPAID` | Lower `limit` or inform user of insufficient credits |
| `409` `TASK_NOT_FINISHED` | Wait and retry `get_acquired_*` |
| `404` `TASK_NOT_FOUND` | Verify ID with `get_tasks` |
| `416` | Stop paging |
