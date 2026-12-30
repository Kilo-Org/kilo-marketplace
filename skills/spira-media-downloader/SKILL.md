---
name: spira-media-downloader
description: >
  Media Downloader on Spira: download a TikTok, YouTube, Instagram, X or
  Facebook video, or its cover image, through the spira CLI. Each new video uses
  one of the plan’s downloads; reading a link and saving its cover are free.

  Use when: "download this TikTok", "save this YouTube video", "get the cover of
  this post", "下载这个视频".

  NOT for: fetching a video to feed another Spira tool (that tool’s skill does
  it), or another Spira tool (each has its own spira-* skill).
argument-hint: '[the video link, and the quality if the user has one in mind]'
allowed-tools: 'Bash, Read'
license: MIT
metadata:
  author: spira-lab
  version: 1.0.0
  homepage: 'https://spira.ai'
  openclaw:
    homepage: 'https://spira.ai'
    requires:
      bins:
        - spira
    install:
      - id: npm
        kind: node
        package: '@spira-lab/cli'
        bins:
          - spira
        label: Install the Spira CLI (npm)
  category: creative-media
  source:
    repository: 'https://github.com/spira-lab/skills'
    path: skills/spira-media-downloader
    license_path: LICENSE
    commit: ec22ad1ec9fc967bf4b5a7c68d2cac6d5aa56625
---

# Media Downloader

Downloads a social video (TikTok, YouTube, Instagram, X, Facebook) or its cover image.

**Price.** No credits. Each new video uses one of the downloads the user’s plan includes; another quality or a retry of the same video is free, and a failed download is handed back. Reading a link and saving its cover never use a download.

## Before you start

Run `spira auth whoami`. If it fails, ask the user to run `spira auth login` (install the CLI first with `npm install -g @spira-lab/cli` when `spira` is missing). Add `--json` to every command whose answer you need to read.

Before the first download in a session, run `spira media quota --json` and read `data.termsAccepted`. If it is false, stop and get the user to accept the terms themselves:

1. Show the user the exact terms link: the `description` of the `nextActions` entry labelled “Accept the video downloader terms” (a Spira downloader page such as `https://…/dashboard/tools/youtube-downloader`). When a download is refused with `MEDIA_TERMS_REQUIRED`, use the link in that answer’s `error.nextActions` instead — it is the page for the link’s own platform. Paste the full link; never paraphrase it as “a downloader page”.
2. Ask the user to open it while signed in to this Spira account, read the terms and tick the box under the link field themselves (it shows without pasting a video link), then tell you when they have done it.
3. When they say so, run `spira media quota --json` again and go on only once `termsAccepted` is true; if it is still false, show the link again.

Do not try the download meanwhile — it is refused with `MEDIA_TERMS_REQUIRED` until the terms are accepted. Never accept the terms for the user, never tick the box through a browser or any other tool, and never say they are accepted before the quota says so.

## Steps

1. **Read the link (free).** `spira media info <url> --json` returns the title, uploader, length and the download options, each with its format id, label and size. Show the user the title and the options.
2. **Check the allowance** when the user may be near their limit: `spira media quota --json` gives the downloads the plan includes (none means unlimited) and how many are used. If none are left, tell the user and stop.
3. **Download.** Tell the user it uses one of their downloads, then `spira media download <url> --json`, with `--format-id <id>` for the option they picked (leave it out for the best quality that has sound). It returns short-lived file links that are already playable: when a platform serves pictures and sound as two tracks, they are joined into one file before the answer comes back. Give the user every link and tell them the links expire soon, so download them now. Pass `--output <path>` to save the file too: a path ending in `/`, or a directory that exists, keeps the service’s file name; any other path is the file itself. If the tracks still come back separately, the CLI joins them with the user’s own ffmpeg and says so when ffmpeg is not installed.
4. **Cover image (free).** `spira media thumbnail <url> --json` saves the cover and returns its link; add `--output <path>` to also save a local copy.

Only download videos the user has the right to save.
