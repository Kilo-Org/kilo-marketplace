---
name: spira-video-cloner
description: >
  Re-skit on Spira: recreate a short reference video (4–30 seconds) with the
  user’s own presenter and product, or swap the product, person or background in
  it. Runs on Spira through the spira CLI and spends credits only after the user
  agrees to the quoted price.

  Use when: "remake this TikTok with my product", "swap the person in this
  video", "复刻这条视频", "把视频里的产品换成我的".

  NOT for: editing a video the user made (use spira-vibe-edit), or another Spira
  tool (each has its own spira-* skill).
argument-hint: '[the reference video link or file, and what to put in it]'
allowed-tools: 'Bash, Read, Write'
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
    path: skills/spira-video-cloner
    license_path: LICENSE
    commit: ec22ad1ec9fc967bf4b5a7c68d2cac6d5aa56625
---

# Re-skit

Recreates a short reference video with the user’s own presenter and product, or swaps elements in it. Three modes:

- **recreate** (UI: **Clone format**): a new video in the reference’s style, with the user’s presenter photo and/or product.
- **replace** (UI: **Swap elements**): the reference video itself, with its product, person or background swapped for the user’s images.
- **replace_model**: the same swap, made directly by a video model the user picks (price and maximum length depend on the model).

**Ask before you price or start.** The word “clone” never means `recreate` or `replace`. If the user did not explicitly choose Clone format or Swap elements, ask them to choose, in one question, together with every other unspecified option (Swap engine, resolution, aspect ratio, and the model for replace_model). Never infer a mode or pick a default the user did not state. After they answer, use those values and do not ask again.

**Price.** Set by the length of the reference video and the resolution or model. Credits are reserved when the run starts; a run that produces nothing is not charged.

## Before you start

Run `spira auth whoami`. If it fails, ask the user to run `spira auth login` (install the CLI first with `npm install -g @spira-lab/cli` when `spira` is missing). Add `--json` to every command whose answer you need to read.

This skill needs CLI 0.0.44 or later: older versions drop the input of the steps below (`spira tools reskit estimate` and the rest), so every step is refused as missing fields. Check it with the CLI's `--version` flag; if it is lower, ask the user to run `npm install -g @spira-lab/cli@latest`.

Keep each step’s request in `spira/spira-video-cloner/<step>.json` (create the folder in the current directory) and pass it as `--input @spira/spira-video-cloner/<step>.json`. Simple values can use `--set field=value` instead, once per field.

## Steps

1. **Reference video.** It must be in the user’s Spira assets and run 4–30 seconds.
   - A link (TikTok, Instagram, YouTube…): `spira tools reskit source --set url=<link> --json`. It returns `video.videoUrl` and `video.durationSeconds`.
   - A local file: `spira assets upload <file> --json`, then `spira tools probe <url> --json` for its length.
   - Longer than 30 seconds: ask which part to keep, then `spira tools reskit trim --set videoUrl=<videoUrl> --set startMs=<ms> --set endMs=<ms> --json`. The part must be 4–30 seconds; use the returned `video.videoUrl` from here on.
2. **Images.** Upload every image the user gives with `spira assets upload <file> --json` and use the returned URL. Never use an image URL the user did not give you.
3. **Price.** `spira tools reskit estimate --input @spira/spira-video-cloner/estimate.json --json` takes exactly four fields, and refuses any other:
   - `mode` (required): `recreate`, `replace` or `replace_model`.
   - `sourceUrl` (required): the reference video URL from step 1.
   - `resolution` (recreate and replace): `480p`, `720p` or `1080p`. Ask when the user did not say; do not silently use a default.
   - `model` (replace_model only, required): one of the models below.

   Nothing else belongs here: `aspectRatio` and `quotedCredits` are start fields, and the estimate refuses them with `Unknown field`. Show the user the `credits` and whether their balance covers them (`sufficient`). Nothing has been created or charged.
4. **Start, only after the user explicitly agrees to that price**, once, with the step for the mode and `quotedCredits` set to the estimate’s `quotedCredits`:
   - `spira tools reskit recreate --input @spira/spira-video-cloner/recreate.json --json`
   - `spira tools reskit replace --input @spira/spira-video-cloner/replace.json --json`
   - `spira tools reskit replace-model --input @spira/spira-video-cloner/replace-model.json --json`

   Few fields need no file: `spira tools reskit recreate --set sourceUrl=<sourceUrl> --set resolution=480p --set quotedCredits=<quotedCredits> --json` sends the same body as the `--input` form. Never pass `mode` here — it is an estimate field and the start refuses it.

   If the price changed, the call is refused with the new price; show it to the user, and only after they agree again, retry with the new `quotedCredits`. Never start the same request twice.
5. **Follow it.** Run `spira tools status <flowId> --wait --json` with the returned flowId. It blocks until the run finishes, then prints the result, so run it once. A run usually takes 30–70 minutes and can hold one percentage (often 24%) for most of that; that alone is not a failure. The run reports its stage as `progress.stage` and `progress.updatedAt` (when that stage started, so a long stage keeps an old value), when the agent started as `progress.startedAt`, and the latest it may finish as `progress.deadlineAt`. Tell the user how long it has been working and that it finishes by `deadlineAt` at the latest; it is only overdue after `deadlineAt`, and then it fails uncharged. `progress.attempt` appears when the run was restarted automatically: its stage starts again from the first, so tell the user it restarted rather than reporting it stuck. If it ends with TIMEOUT, run it again with the same flowId; `spira tools status <flowId>` reads the current state without waiting.
6. On COMPLETED, give the user every result link and the credits charged. On FAILED, tell them the error and that they were not charged; retrying is done on Re-skit’s page in the Spira web app.

## Start fields per mode

These belong to the step that starts the run (step 4), never to the estimate, which takes only `mode`, `sourceUrl`, `resolution` and `model`. All three start steps take `sourceUrl` and `quotedCredits`. A `productId` is only for a product saved in the user’s Brand Space, and always comes with `productImageUrl`; leave it out unless the user gives one.

| Field | recreate | replace | replace-model | What it is |
| --- | --- | --- | --- | --- |
| `avatarImageUrl` | optional | — | — | The user’s presenter photo. |
| `productImageUrl` | optional | optional | optional | The user’s product image. |
| `productId` | optional | optional | optional | The Brand Space product the image belongs to. |
| `personImageUrl` | — | optional | optional | The person to put in the video. |
| `backgroundImageUrl` | — | optional | optional | The background to put in the video. |
| `instruction` | optional | — | — | Extra direction for the remake, up to 1000 characters. |
| `aspectRatio` | optional | required | required | `9:16`, `16:9` or `1:1`. |
| `resolution` | optional | optional | — | `480p`, `720p` or `1080p`; must match the estimate. |
| `model` | — | — | required | Must match the estimate. |

replace and replace-model need at least one of `productImageUrl`, `personImageUrl` and `backgroundImageUrl`.

## Models for replace_model

| Model | 480p | 720p | 1080p | Longest reference |
| --- | --- | --- | --- | --- |
| Seedance 2.5 | `seedance-2.5-fast-480p` | `seedance-2.5` | `seedance-2.5-1080p` | 30 s |
| Wan | `wan-3.0-480p` | `wan-3.0` | `wan-3.0-1080p` | 15 s |
| Omni | — | `gemini-omni-1.2-720p` | `gemini-omni-1.2-1080p` | 15 s |
| Kling | — | `kling-4.0-720p` | `kling-4.0-1080p` | 30 s |

Only Wan renders at the chosen `aspectRatio`; Seedance keeps the reference’s frame, and Omni and Kling render at the reference’s shape. Each model takes a reference up to its own length; the estimate refuses one that is too long, so offer a shorter part or another model.

Runs started here also appear in Re-skit’s History on the Spira web app.
