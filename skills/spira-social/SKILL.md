---
name: spira-social
description: >
  Draft, publish and manage posts on the user's connected social accounts (X /
  Twitter, TikTok, LinkedIn, YouTube, Instagram) with the spira CLI: resolve the
  account, write a draft, get explicit confirmation, publish, and report the
  result.

  Use when: "post this to TikTok", "tweet this", "publish my draft", "delete
  that draft", "how did my TikTok do", "发到抖音/推特", "发布这条草稿".

  NOT for: making the video or image itself (use spira-maxima or spira ai jobs),
  or Spira's internal account pool.
argument-hint: '[what to post, and where]'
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
    path: skills/spira-social
    license_path: LICENSE
    commit: ec22ad1ec9fc967bf4b5a7c68d2cac6d5aa56625
---

# Spira Social

This file is the map. The procedure — the order of calls, the confirmation
rule, per-platform quirks and content rules — is served after sign-in by
`spira skill read spira-social publish`. Where the two disagree, the
procedure wins.

## 1. Preflight (once per session, before anything else)

Run these in one turn. IF either fails, stop, and tell the user exactly what
is missing and the command that fixes it; post nothing.

```bash
spira auth whoami                          # else: spira auth login
spira skill read spira-social publish      # the procedure; else: update the CLI (npm install -g @spira-lab/cli)
```

Read the whole procedure the second command prints, and follow it. Do not
continue from memory of an earlier read.

## 2. Never

- Publish without the user's explicit yes in this conversation, given after
  they saw the exact post. `--confirm` is required by the CLI for that reason:
  never add it on your own.
- Delete a draft or cancel a scheduled post the user did not ask to remove.
- Invent an account id: it always comes from `spira social accounts list`.
