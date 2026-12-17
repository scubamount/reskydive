# Agent guide (how an LLM should use this wiki)

This wiki is written for LLM coding agents working on or with this repository.
It is plain Markdown, deterministic, and regenerable.

## Reading order

1. `overview.md`: what the project is and how to run it.
2. `architecture.md`: module map and data flow.
3. `command-language.md`: the exact command grammar and semantics.
4. `recipes.md`: permission boundaries, review and offline replay.
5. `reference-errors.md`: exact error strings; check here before changing
   messages, because tests assert them verbatim.
6. `reference-config.md` / `reference-cli.md`: user-facing surface.
7. `reference-symbols.md`: signatures and docstrings for every public symbol.
8. `reference-events.md`, `reference-schema.md`: protocol and persistence.
9. `models.md`, `platforms.md`, `recipes.md`, `glossary.md` as needed.

## Ground rules for agents editing this repo

- **Do not change error strings casually.** They mirror the original app and
  are asserted in `scubadive/tests/`. See `reference-errors.md`.
- **Keep it stdlib-only** (`pyproject.toml` has `dependencies = []`). Optional
  external tools (`ffmpeg`, `screencapture`, `osascript`, `ydotool`, `grim`,
  `powershell.exe`, PyObjC) must fail visibly when unavailable.
- **No OpenAI code or assets.** Behavior and wording follow `FINDINGS.md` and
  `docs/PROTOCOL.md`.
- **Not a git repo upstream of you?** Check `git status` before edits; the
  repo is hosted at `scubamount/scubadive`.
- **Run before finishing**:
  ```sh
  python3 -m pytest scubadive/tests -q
  python3 -m compileall -q scubadive
  python3 tools/build_wiki.py --check
  ```
- **If you change the CLI, config dataclasses, event tuples, schema, error
  strings, or tests**, regenerate the wiki:
  ```sh
  python3 tools/build_wiki.py
  ```
  Curated pages (this file, overview, architecture, command-language, models,
  platforms, recipes, glossary) are edited by hand.

## Quick facts agents get wrong

- `move` uses `X,Y` with commas; relative uses explicit signs (`move +10,-5`).
  Drawing commands use a single four-value tuple (`line 0,0,10,10`).
- `click X,Y` moves first. A **plain left click** on a drawing dismisses it and
  returns `{"dismissed": [...], "message": "Dismissed annotation."}` and does
  **not** send the click to the OS.
- `hold` on a mouse button stays `name="hold", action="mouse"` (not `down`).
- `sleep` alone is a no-op; `sleep 250` and `sleep250` are 250 ms.
- `parse_reply` is lenient and stops at the first bad line; `parse_commands`
  is strict and raises. `parse_reply` defaults to 8192 bytes. `parse_commands`
  has no limit unless supplied. Never execute the prefix of an invalid batch.
- Use `MemoryPlatform` for rehearsal. A demo, dry run or model claim does not
  verify a desktop result. Only an independent app check can do that.
- `session.history` is an **engine -> client** event (`SERVER_EVENTS`).
- Task store methods are lock-guarded; a single `TaskStore` can be shared.
- `confirm` needs `local_mac` and `text` needs `can_key_text`. Only symbolic
  hotkeys need `symbolic_hotkeys`. The parser treats `hotkey ctrl+k` as `press`.

## Machine-readable metadata

`llm-wiki/manifest.json` lists every page with description, curated flag,
byte size and SHA-256. Use it to detect drift (`tools/build_wiki.py --check`).

## Editing the wiki

- Curated pages: edit directly in `llm-wiki/*.md` (listed in `CURATED` in
  `tools/build_wiki.py`; add new curated pages there too).
- Generated pages (`reference-*.md`, `index.md`) are overwritten; change the
  generators in `tools/build_wiki.py` instead.
- `manifest.json` is always regenerated.
