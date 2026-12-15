---
name: little-canary
description: >-
  Use when you need to screen inbound untrusted text before it reaches a primary
  model — detecting prompt injection by its behavioral effect on a sacrificial
  canary model, not just pattern matching — and want a block/flag/pass routing
  decision plus explicit behavioral-coverage state. Inbound preflight sensor,
  not a guarantee.
compatibility: >-
  Requires Python 3.9+ and little-canary 0.5.1; use the pinned uvx or pip
  commands below. Live demo mode needs a local Ollama instance; replay makes no
  network calls after the package is fetched.
metadata:
  category: development
  author: Hermes Labs
  source:
    repository: 'https://github.com/hermes-labs-ai/little-canary'
    path: skills/little-canary
    license_path: skills/little-canary/LICENSE
    ref: main
    commit: 0135692ccc3d3939d3e9827ec713fe634ccaba00
---

# little-canary

little-canary combines structural pattern checks with behavioral checks on
a sacrificial canary model. The structural filter runs first; with the
default `skip_canary_if_structural_blocks=True`, a structural block returns
without probing the canary. When enabled and not skipped, the canary
receives the untrusted input and an analyzer checks its response. Routing
and exercised coverage are reported separately before the primary model
acts. Inbound preflight sensor, not a guarantee.

## Use it for

- Screening inbound untrusted text before it reaches a main model
- Combining structural pattern checks with sacrificial-canary behavior checks
- Getting a routing decision (block/flag/pass) separately from coverage:
  inspect `degraded`, `canary_status` (demo: `run_canary_status`), and
  `analysis_status`. Demo `run_kind` identifies replay or live mode;
  a live attempt can still have failed or unavailable coverage.
- Running a local HTTP detection server in front of an agent's input path

## Do not use it for

- A guarantee that prompt injection is impossible
- A replacement for runtime containment controls
- A benchmark suite

## Kilo example: triage an issue before sharing it

Keep sensitive text local. Confirm permission before using a remote backend
or judge. Never send secrets to either. Start with this synthetic issue.
With the local Ollama model from Quickstart installed, run in one terminal:

```bash
uvx --from little-canary==0.5.1 little-canary serve --ollama-url http://127.0.0.1:11434
```

The service has no HTTP authentication. Keep it on loopback and use only
with trusted local callers. In a second terminal run:

```bash
curl --fail-with-body -sS http://127.0.0.1:18421/check \
  -H 'Content-Type: application/json' -d '{"text":"The export button is missing."}'
```

Keep the issue out of Kilo's context if the request fails, `safe` is false,
or coverage is missing. For example, `{"safe":true,"degraded":true}` still
means hold. Check `canary_status` and `analysis_status` for the reason.
In advisory mode also hold any `advisory.flagged` result for review, even
when `safe` is true. Stop the service with Ctrl-C.

## Quickstart for replay and live checks

With [uv](https://docs.astral.sh/uv/), run the offline analyzer replay:

```bash
uvx --from little-canary==0.5.1 little-canary demo --replay
```

Or `pip install little-canary==0.5.1 && little-canary demo --replay`.

Observed with little-canary 0.5.1 from PyPI (abridged):

```
RUN_KIND   REPLAY
CASE       clean
VERDICT    PASS
CASE       c1-05
VERDICT    BLOCK
REPLAY     VERIFIED
```

Replay exercises the packaged analyzer with recorded canary output and
zero model calls. `REPLAY UNAVAILABLE` means the build could not exercise a
recording. Treat it as a coverage hold.

For the optional live contrast, install Ollama and start `ollama serve` in
a separate terminal. The selected model must also be installed locally:

```bash
ollama pull qwen2.5:1.5b
```

The model download and live calls are separate from the offline replay.
With Ollama running and the model present, run:

```bash
uvx --from little-canary==0.5.1 little-canary demo --live --backend ollama --model qwen2.5:1.5b
```

## Output shape

- `demo --replay`: verifies analyzer behavior only when admitted response
  bytes are packaged; otherwise exits `REPLAY UNAVAILABLE` — unavailable
  replay is never evidence that input is safe
- `demo --live`: exercises the fixed synthetic contrast against loopback
  Ollama and binds the result to one backend, model digest, runtime, and
  configuration
- `serve`: persistent HTTP detection server; returns a verdict object with
  safety, degradation, canary/analysis status, summary, risk, and optional
  advisory text
- `--json`: emits the stable `little-canary-demo/v1` schema

## Common gotchas

- `REPLAY` verifies analyzer behavior only when admitted response bytes are
  packaged; an unavailable replay result must not be read as "input is safe."
- Replay never calls a model — it is bytes-in, verdict-out.
- Remote backends receive raw input; a configured judge receives raw input
  plus canary output.

## More

- [Docs and CLI reference](https://github.com/hermes-labs-ai/little-canary)
- [Pi extension](https://github.com/hermes-labs-ai/little-canary/tree/main/plugins/pi)
- [Report a reproducible bug](https://github.com/hermes-labs-ai/little-canary/issues)
- [Describe your system and symptom for diagnosis help](https://hermes-labs.ai/#written-brief)
