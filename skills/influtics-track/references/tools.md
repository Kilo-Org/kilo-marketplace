# Influtics MCP tools — tracking reference

Server: `influtics` (`https://mcp.influtics.com/mcp`, Streamable HTTP, OAuth).

## Video Tracking

- `track_video(urls: string[])` — Start tracking up to 10 videos by URL.
  Example: `track_video(["https://www.tiktok.com/@user/video/123"])`
- `untrack_video(video_id | url)` — Stop tracking one video.
- `update_videos_by_url(url, { notes?, campaign?, tags?, budget?, status? })` — Edit metadata.
- `list_tracked_videos({ sort_field?: "views" | "likes" | "engagement", platform?: string[], page_size?: number, page?: number })` — Paginated, sortable list.
  Example: `list_tracked_videos({ sort_field: "views", platform: ["tiktok"], page_size: 3 })`
- `get_video_stats(video_id | url)` — Views, likes, comments, reposts, engagement rate.

## Blogger Insights

- `get_blogger_details({ username, platform })` — Profile & audience metrics.

## Notes

- Supported (11): TikTok, Instagram, YouTube, Facebook, Threads, Telegram, Pinterest, VK, OK, Dzen, Likee — same URL flow for single videos.
- Two modes: single videos by URL via `track_video`; full creator profiles tracked in the Influtics dashboard, queried here via `list_tracked_videos` / `get_video_stats` / `get_blogger_details`.
- `youtu.be` short links are accepted as-is.
- If a video is unknown, offer to track it and get the user's confirmation before calling `track_video`, then query stats.
