---
name: influtics-track
description: >-
  Track single influencer videos by URL and full creator profiles in Influtics
  across TikTok, Instagram, YouTube, Facebook, Threads, Telegram, Pinterest, VK,
  OK, Dzen, Likee. Use when the user wants to track a video, track a creator
  account, untrack a video, update video metadata, list tracked videos, get
  video stats, or look up a blogger/creator profile.
metadata:
  author: influtics
  version: '1.0'
  category: business
  source:
    repository: 'https://github.com/Influtics/influtics-plugin'
    path: skills/influtics-track
    license_path: LICENSE
    ref: main
    commit: 77351c2db374afc4674c18bfbf539b28f6a36633
---

# Influtics — Video Tracking

Use the Influtics MCP server to track influencer content. Auth is OAuth in the
browser — the user signs in with their Influtics account and picks an
organization. Never ask for API keys or passwords.

Supported networks (11): TikTok, Instagram, YouTube, Facebook, Threads, Telegram, Pinterest, VK, OK, Dzen, Likee — same flow for all.

## Two tracking modes

1. **Single videos by URL (via MCP):** when the user asks to track a video/post URL → `track_video` registers it and starts collecting stats.
2. **Full creator profiles (via Influtics dashboard):** track a whole creator account once — every current and future video flows into the same analytics. Query anything tracked (single videos and creator videos alike) here via `list_tracked_videos`, `get_video_stats`, and `get_blogger_details`.

## Tools (via `influtics` MCP server)

- `track_video` — Start tracking videos by URL (up to 10 per call). Input: list of video/post URLs.
- `untrack_video` — Stop tracking a video.
- `update_videos_by_url` — Edit video metadata (notes, campaign, tags, budget, status) by URL.
- `list_tracked_videos` — Paginated list with sorting & filtering. Supports `sort_field` (e.g. `views`), `platform` filter (e.g. `["tiktok"]`), `page_size`.
- `get_video_stats` — Performance stats for one tracked video (views, likes, comments, reposts, engagement rate).
- `get_blogger_details` — Creator profile & audience metrics by username + platform.

## Workflow

1. Only call `track_video` when the user explicitly asks to track a video/post URL (for example, "Track this TikTok https://www.tiktok.com/@user/video/123"). If the user only pastes a URL with a question about it, check existing stats with `list_tracked_videos` or `get_video_stats` first and offer to track it if it is not tracked yet.
2. To answer "what am I tracking?", call `list_tracked_videos` with the
   requested sort/filter. Default to `page_size: 10`, `sort_field: "views"` when
   the user says "top".
3. To answer "how did this video do?", resolve the URL to a tracked video via
   `list_tracked_videos` or `get_video_stats` directly.
4. For creator questions ("who is this blogger, what's their engagement?"),
   call `get_blogger_details`.

See [tools reference](references/tools.md) for argument shapes and examples.

## Rules

- Never invent view/like counts. Always call a tool and quote what it returns.
- If a video is not tracked yet, offer to track it first with `track_video`.
- Keep URL handling exact — pass the full URL the user gave, including
  `youtu.be` short links.
- Confirm before state-changing actions: never call `untrack_video` or
  `update_videos_by_url` without the user's explicit confirmation (untracking
  stops stats collection; updates change stored metadata), and only call
  `track_video` on explicit tracking intent (it consumes tracking quota).
