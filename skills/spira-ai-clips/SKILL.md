---
name: spira-ai-clips
description: >
  AI Clips on Spira: cut a long talking video (a podcast, interview or talk)
  into short clips, with the user choosing the subjects half-way. Runs on Spira
  through the spira CLI and spends credits only after the user agrees to each
  quoted price.

  Use when: "cut this podcast into shorts", "find the best moments in this
  video", "把长视频切成短视频".

  NOT for: making a new short from a topic or script (use spira-ai-shorts), or
  another Spira tool (each has its own spira-* skill).
argument-hint: '[the long video link or file, and the clip length]'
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
    path: skills/spira-ai-clips
    license_path: LICENSE
    commit: ec22ad1ec9fc967bf4b5a7c68d2cac6d5aa56625
---

# AI Clips

Cuts a long talking video into short clips. The run is paid in two parts: the analysis, then the clips the user approves after seeing the subjects it found.

**Price.** Set by the length of the source video and the finishing options. Each part is quoted before it is charged; a run that produces nothing is not charged.

## Before you start

Run `spira auth whoami`. If it fails, ask the user to run `spira auth login` (install the CLI first with `npm install -g @spira-lab/cli` when `spira` is missing). Add `--json` to every command whose answer you need to read.

This skill needs CLI 0.0.44 or later: older versions drop the input of the steps below (`spira tools ai-clips estimate` and the rest), so every step is refused as missing fields. Check it with the CLI's `--version` flag; if it is lower, ask the user to run `npm install -g @spira-lab/cli@latest`.

Keep each step’s request in `spira/spira-ai-clips/<step>.json` (create the folder in the current directory) and pass it as `--input @spira/spira-ai-clips/<step>.json`. Simple values can use `--set field=value` instead, once per field.

## Steps

1. **Source video** (10 seconds to 2 hours, up to 500 MB).
   - A link (YouTube, TikTok, Instagram, X, Facebook…): `spira tools ai-clips source --set url=<link> --json`. It returns `video.videoUrl`, `video.durationSeconds` and `video.sizeMB`.
   - A local file: `spira assets upload <file> --json`, then `spira tools probe <url> --json` for its length and size.
2. **Price the analysis.** `spira tools ai-clips estimate --input @spira/spira-ai-clips/estimate.json --json` with `durationSeconds` (from step 1), `targetDurationSeconds`, and `addCaptions` / `withHook` / `reframing` when they apply. `reframing` is set when the clips' shape differs from the source's; it does not move the price, it only tells you in `assumptions.finishing` why a finishing pass runs. Show the user `estimatedCredits` and whether their balance covers them (`sufficient`).
3. **Start, only after the user explicitly agrees to that price**, once: `spira tools ai-clips submit --input @spira/spira-ai-clips/submit.json --json` with the fields below. It returns a flowId.
4. **Wait for the analysis.** Run `spira tools status <flowId> --wait --json` with the returned flowId. It blocks until the run stops at DRAFT for the user's decision (or FAILED), then prints it. If it ends with TIMEOUT, run it again with the same flowId; `spira tools status <flowId>` reads the current state without waiting.
5. **Let the user choose.** `spira tools ai-clips plan --set flowId=<flowId> --json` lists the `scenes` (subjects, with index and summary), the `plannedClips`, and `approveCredits` with `sufficient`. Show the user the subjects and the price of making the clips, and ask which subjects to keep.
6. **Approve, only after the user explicitly agrees to `approveCredits`**, once: `spira tools ai-clips approve --input @spira/spira-ai-clips/approve.json --json` with `flowId` and `sceneIndexes` (the chosen scene indexes; leave it out for all). It charges the quoted credits. Then run `spira tools status <flowId> --wait --json` until COMPLETED or FAILED.
7. **Results.** On COMPLETED, `spira tools ai-clips plan --set flowId=<flowId> --json` lists every clip URL in `clips` and the `segments` of the final video. Give the user every link and the credits charged.
   - To keep only some segments in the final video: `spira tools ai-clips recut --input @spira/spira-ai-clips/recut.json --json` with `flowId` and `keepSegmentIndexes` (indexes of `segments` that have a clip). It is free.
8. On FAILED, tell the user the error and that the failed part was not charged; retrying is done on AI Clips’ page in the Spira web app.

## Submit fields

| Field | Needed | What it is |
| --- | --- | --- |
| `videoUrl` | yes | The source URL from step 1. |
| `targetDurationSeconds` | yes | Clip length: `15`, `30` or `60`. Must match the estimate. |
| `platform` | no | Where the clips go: `tiktok`, `reels`, `shorts`, `meta`, `linkedin`, `x` or `youtube`; sets the frame shape. |
| `outputAspectRatio` | no | Frame shape of the clips (`9:16`, `16:9`, `1:1`) when no platform is given. |
| `aspectRatio` | no | Frame shape of the source, when known. |
| `sizeMB` | no | Size of the source, from step 1. |
| `sourceFileName` | no | File name of the source, from step 1. |
| `addCaptions` | no | Burned-in captions. Must match the estimate. |
| `captionPreset` / `captionPosition` | no | Caption look and place; only with captions. |
| `withHook` | no | An opening hook on each clip. Must match the estimate. |
| `speechLanguage` | no | Language spoken in the source (`auto`, `en`, `es`, `zh`…); default auto. |
| `momentsPrompt` | no | What to look for, up to 500 characters (“the moments about pricing”). |
| `editingStyle` | no | A hint to the cut model, not a visual filter: `film`, `geometric_gradient`, `glitch`, `glitter_gradient` or `paper`. The names are legacy and nothing renders them; leave it out to let the model choose. |

Leave optional fields out unless the user asks for them. Draft the whole request from the conversation and ask for anything still missing in one message.

## approve fields

- `flowId`: the run.
- `sceneIndexes`: indexes from `scenes`; leave it out for all.
- `deliverAs`: `render` (default) finishes the clips; `draft` stops at editor drafts the user opens on the web.

Runs started here also appear in AI Clips’ History on the Spira web app.
