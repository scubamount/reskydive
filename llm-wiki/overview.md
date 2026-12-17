# Overview

Scubadive turns a model reply into desktop commands you can inspect. Run the
same command sequence against a virtual screen before granting desktop input.
The Python core requires Python 3.11 or later and no third-party packages.
Native operations depend on the host, helpers and permissions.

## Quick start

```sh
python3 -m scubadive exec --platform memory --record two-clicks.jsonl 'circle 80,60,12 red\nclick 80,60\nclick 80,60'
python3 -m scubadive replay two-clicks.jsonl
```

Only the second click reaches the memory backend. The first dismisses the
circle. Replay displays the record without running commands. See the
[recipes](recipes.md) for model, Python and HTTP examples.

## What is in the box

| Area | Module(s) | What it does |
| --- | --- | --- |
| Command language | `scubadive/commands.py`, `scubadive/geometry.py` | Parse and validate reply lines into `Command` objects with exact error strings |
| Executor | `scubadive/executor.py` | Runs commands against a platform; tracks held keys/modifiers/buttons, confirmation, screenshots, annotation dismissal |
| Drawings/ink | `scubadive/drawings.py` | Glass annotation nodes, canvases (max 32), ink strokes, selection copy/cut/paste |
| Platforms | `scubadive/platforms/` | `macos`, `linux` (Omarchy/Wayland/X11), `wsl`, `windows`, `memory` |
| Models | `scubadive/models.py`, `scubadive/config.py` | `echo`, `openai-compatible`, `command`, `script` providers and `ModelSpec` config |
| Session loop | `scubadive/session.py`, `scubadive/prompts.py` | model -> parse -> execute -> feedback/picture -> model; system prompt |
| Action record | `scubadive/records.py` | Keeps outcomes without raw command text or images |
| Wire protocol | `scubadive/protocol.py` | Scubadive v1 event vocabulary, 65,536-byte frame limit, decoder |
| Task store | `scubadive/store.py` | SQLite schema modelled on `primary.sqlite3` v2, thread-safe |
| Media helpers | `scubadive/codec.py` | 48 kHz stereo PCM checks, Opus via ffmpeg, Annex B AVC/HEVC parsing, frame-token estimate |
| Interfaces | `scubadive/cli.py`, `scubadive/server.py` | `scubadive` CLI and a stdlib HTTP engine |

## Repository layout

```
FINDINGS.md            historical findings about the original app
rea-evidence/          raw analysis artifacts (strings, reflection, Mach-O, xrefs)
docs/PROTOCOL.md       observable wire/command/store contract
docs/ARCHITECTURE.md   implementation walkthrough
scubadive/             clean-room package (stdlib only)
scubadive/platforms/   per-OS backends
scubadive/tests/       pytest tests and offline fixtures
tools/build_wiki.py    regenerates the generated pages of this wiki
tools/findrefs.py      ARM64 code-reference scanner used for RE
examples/config.toml   sample user-model configuration
llm-wiki/              this wiki
```

## Design principles

- **Clean-room**: original code and wording; no OpenAI code or assets. Observed
  error strings and limits are reproduced because they are the contract.
- **Stdlib only**: `urllib`, `sqlite3`, `subprocess`, `http.server`, `json`,
  `tomllib`, `dataclasses`. `ffmpeg` is optional (Opus helpers only). PyObjC
  Quartz is needed for the native macOS adapter.
- **Pluggable models**: any OpenAI-compatible endpoint, local CLI, Python
  callable, or the offline echo model.
- **Testable offline**: `MemoryPlatform` records simulated input; the echo model
  makes end-to-end tests deterministic.

## Known omissions (out of clean-room scope)

- WebRTC/LiveKit transport and microphone/system-audio capture (only codec
  helpers exist).
- `files` / `history_blobs` / attachment APIs in `TaskStore` (tables exist,
  no accessors).
- Emitting `session.history` / `memory.history.page` from `Session`.
- A native glass-overlay renderer (drawings are modelled as data; there is no
  on-screen overlay window).
- Sign-in/auth, Statsig analytics, and remote-engine pairing.

Next: [`agent-guide.md`](agent-guide.md) (for LLM agents) or
[`architecture.md`](architecture.md).
