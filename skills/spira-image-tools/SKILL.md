---
name: spira-image-tools
description: >
  Image Tools on Spira: enhance, crop to a social size, compress or convert an
  image, through the spira CLI. Free; each result is saved as a new image in the
  user’s Spira assets.

  Use when: "sharpen this photo", "crop this to 9:16", "make this image
  smaller", "convert to webp", "把图片裁成竖版".

  NOT for: generating or editing image content with AI (use
  spira-asset-generator or spira-edit-image), removing a background (use
  spira-bg-removal), enlarging an image or raising its resolution (use
  spira-upscale), or another Spira tool (each has its own spira-* skill).
argument-hint: '[the image file or link, and what to do to it]'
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
    path: skills/spira-image-tools
    license_path: LICENSE
    commit: ec22ad1ec9fc967bf4b5a7c68d2cac6d5aa56625
---

# Image Tools

Enhances, crops, compresses or converts one of the user’s images. Free; the original is kept and each result is saved as a new image.

## Before you start

Run `spira auth whoami`. If it fails, ask the user to run `spira auth login` (install the CLI first with `npm install -g @spira-lab/cli` when `spira` is missing). Add `--json` to every command whose answer you need to read.

The image must be in the user’s Spira assets: upload a local file with `spira assets upload <file> --json` and use the returned URL. Never use an image URL the user did not give you.

## Commands

Each returns the new image’s link; give it to the user. To chain operations, pass the returned link to the next command.

| Command | What it does | Options |
| --- | --- | --- |
| `spira image enhance <imageUrl> --json` | Reduces noise, then sharpens. Does not change the resolution; to enlarge an image use spira-upscale. | `--denoise <0-100>` (default 30), `--sharpen <0-100>` (default 40), `--format png\|jpeg\|webp` (default png) |
| `spira image crop <imageUrl> --json` | Centre-crops and resizes to a social size. | `--preset` `square` 1080×1080 (default), `portrait` 4:5 1080×1350, `story` 9:16 1080×1920, `landscape` 16:9 1920×1080, `wide` 1.91:1 1200×628, `original` keeps the size; `--format png\|jpeg\|webp` (default jpeg) |
| `spira image compress <imageUrl> --json` | Re-encodes smaller, optionally shrinking the longest side (never enlarging). | `--quality <10-100>` (default 75), `--max-long-edge <pixels>`, `--format jpeg\|webp` (default jpeg; webp is smaller) |
| `spira image convert <imageUrl> --format <format> --json` | Converts to PNG, JPG or WebP. A transparent image turned into JPG gets a white background. | `--format png\|jpeg\|webp` (required) |
