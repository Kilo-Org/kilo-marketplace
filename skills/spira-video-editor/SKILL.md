---
name: spira-video-editor
description: >-
  Review and edit a video with the user through the Spira local video editor.
  Use when the user wants to open a video (a local file or a finished Spira
  agent job) in the Spira editor, leave comments on it in the browser, and have
  you make those changes. Requires the `spira` CLI.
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
    path: skills/spira-video-editor
    license_path: LICENSE
    commit: ec22ad1ec9fc967bf4b5a7c68d2cac6d5aa56625
---

# Spira video editor

The user comments on a video in a local browser page; you make the changes on this machine and hand back a new
version. The page is only the interface: nothing is sent to Spira and nothing edits the video but you.

## 1. Open the editor (once)

The editor keeps all its data (comments, frames, versions, its `work/` folder) in `spira/spira-video-editor/`
under the folder the session was opened in, never in the user's home. Create it there and note the absolute path
it prints as `<dir>`; every `spira editor` command below gets `--dir "<dir>"`, the same value each time:

```bash
mkdir -p spira/spira-video-editor && cd spira/spira-video-editor && pwd
```

Start the studio with the Bash tool **in the background** (`run_in_background: true`). It keeps running:

```bash
spira editor --video "<path to video>" --agent --dir "<dir>" --json      # a local file
spira editor <jobId> --agent --dir "<dir>" --json                         # a finished Spira agent job (needs `spira auth login`)
```

Read its output file for the JSON result: `data.studioId`, `data.url` (already opened in the browser) and
`data.workDir`. Tell the user the URL and that they can add comments, tick them and press **Send to agent**.

If it fails with "already open in another studio", the studio is running already: use its studioId and go on.

## 2. Wait for changes

Run this with the Bash tool **in the background** too, then end your turn. You are notified when it finishes:

```bash
spira editor wait <studioId> --dir "<dir>" --json
```

It finishes when the user presses Send. Its JSON `data` is the batch:

- `batchId`
- `video.path`: the version the comments were written on, plus `width`, `height` and `duration` (seconds)
- `workDir`: where your work and output go
- `notes[]`: `id`, `scope`, `timeSeconds`, `region`, `point`, `text` and `frameImage`
  - `scope` is `video` (the whole video), `frame` (the moment `timeSeconds`), `region` (an area at that moment) or
    `point` (a spot pinned at that moment: `point` is `{x, y}`, and the change is about what is there).
  - `region` is `{x, y, width, height}` as fractions of the frame from the top-left. In pixels: `x * width`,
    `y * height` and so on.
  - `frameImage`, when present, is the frame the user looked at. Read it before deciding what they mean.

If the user wants to stop, stop the background studio task and do not start another wait.

## 3. Make the changes

- Never change `video.path` itself. Write the new video into `workDir` under a new name, such as
  `v<next>-<batchId>.mp4`.
- Change only what each comment asks for. Keep the resolution, frame rate, audio and length unless a comment asks
  otherwise.
- Use the tools on this machine. `ffmpeg` and `ffprobe` cover most edits; check `ffmpeg -version` first. If a needed
  tool is missing, ask the user, or answer with `--failed` and say what is missing.
- Make every change you can in one render rather than one render per comment.
- Check the result before delivering. For example, extract a frame at a comment's time with ffmpeg and look at it.

## 4. Deliver, then wait again

Write the results file into `workDir`, one entry per comment:

```json
[{ "noteId": "<id>", "outcome": "fixed", "note": "Logo scaled to 60%, moved 40px up" }]
```

`outcome` is `fixed`, `partly` or `not_fixed`. The `note` is one line the user reads: what changed, or why not. A
comment you leave out shows up as "not reported". Then deliver:

```bash
spira editor deliver <studioId> --dir "<dir>" --batch <batchId> --video "<workDir>/<new video>" --results "<workDir>/results.json" --json
spira editor deliver <studioId> --dir "<dir>" --batch <batchId> --failed "<reason>" --json   # nothing could be done
```

The page switches to the new version and shows each outcome. Briefly tell the user what you did, then go back to
step 2 and start `wait` in the background again.

Notes:
- A `--video` is needed whenever any comment is `fixed` or `partly`.
- If you lost a batch (for example after a restart), run `wait` again and the same batch comes back until you
  deliver it.
- If `wait` or `deliver` says no studio is running, the user closed it. Start it again (step 1); the comments and
  versions are kept.
