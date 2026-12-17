# Scubadive

Scubadive is a clean-room desktop computer-use agent in Python 3.11+. It gives
any model you supply a line-based desktop command language, an executor that
runs offline against a memory backend, and native backends for macOS, Linux,
WSL, and Windows.

- **No runtime dependencies:** Python 3.11+ standard library only.
- **Pluggable models:** Ollama, vLLM, LM Studio, llama.cpp, any
  OpenAI-compatible endpoint, local CLI commands, in-process callables, or the
  offline echo model.
- **Cross-platform backends:** macOS, Linux/Omarchy (Wayland/Hyprland and
  X11), WSL, native Windows, plus an in-memory platform for tests and demos.
- **Evidence-backed:** the command language, error strings, and wire
  vocabulary follow `FINDINGS.md` (reverse-engineered from the original app)
  and `docs/PROTOCOL.md` (the observable contract).
- **LLM wiki:** `llm-wiki/` is a machine-readable documentation set with
  generated reference pages and a SHA-256 manifest.

Project site: <https://scubamount.github.io/scubadive/>

![Scubadive social card](site/assets/og-card.png)

## Quick start

```sh
python3 -m pytest scubadive/tests -q                 # 91 tests
python3 -m scubadive platforms                       # list backends + detected platform
python3 -m scubadive parse 'move 10,20\nclick'       # parse a reply into JSON commands
python3 -m scubadive exec --platform memory $'move 10,10\nclick'
python3 -m scubadive prompt --width 1920 --height 1080
python3 -m scubadive run --config examples/config.toml "open Safari"
python3 -m scubadive serve --port 8765 --platform memory
```

Install the console script with `pip install -e .`, or run
`python3 -m scubadive` from the checkout.

## CLI

| Command | Purpose |
| --- | --- |
| `scubadive platforms` | List platform backends with capabilities and the detected platform |
| `scubadive models` | List configured models from the config file |
| `scubadive parse TEXT` | Parse a reply into commands (`--strict`, `--width/--height`) |
| `scubadive exec TEXT` | Execute a reply (`--platform`) |
| `scubadive run [PROMPT]` | One-turn or interactive session (`--model`, `--platform`, `--steps`, `--persist`, `--verbose`) |
| `scubadive prompt` | Print the system prompt (`--width`, `--height`) |
| `scubadive serve` | Run the local HTTP engine (`--host`, `--port`, `--platform`) |

`parse` and `exec` read stdin when no TEXT is given and expand literal `\n`
into line breaks when the argument contains no real newline.

## Linux setup

Input on Linux goes through `ydotool` (Wayland, also X11) or `xdotool` (X11 only).
`ydotool` needs its daemon running with access to `/dev/uinput`:

```sh
sudo ydotoold --socket-path="$XDG_RUNTIME_DIR/.ydotool_socket" --socket-own="$(id -u):$(id -g)" &
export YDOTOOL_SOCKET="$XDG_RUNTIME_DIR/.ydotool_socket"
```

If the daemon is not reachable, input commands fail with an error that names
`ydotoold` instead of silently doing nothing.

Screenshots use `grim` on wlroots compositors (Hyprland, Sway), `spectacle` on
KDE Plasma Wayland, `gnome-screenshot` on GNOME Wayland, and ImageMagick
`import` or `scrot` on X11. Whole-desktop captures are cropped to the active
display when ImageMagick is installed. On multi-monitor setups, absolute
coordinates currently address the display at the desktop origin.

## Configuration

Config is TOML or JSON (`--config PATH`, `$SCUBADIVE_CONFIG`, or
`~/.config/scubadive/config.toml`). See [`examples/config.toml`](examples/config.toml).

```toml
default_model = "local"

[[models]]
id = "local"
provider = "openai-compatible"
model = "qwen2.5-vl:7b"
base_url = "http://localhost:11434/v1"
api_key_env = "OLLAMA_API_KEY"

[[models]]
id = "echo"
provider = "echo"
[models.extra]
reply = "move 10,10\nclick"
```

Providers: `openai-compatible` (POST `<base_url>/chat/completions`, vision
`image_url` data URLs), `command` (argv command; JSON prompt on stdin, reply on
stdout), `script` (in-process callable), `echo` (offline deterministic).

## Library usage

```python
from scubadive import Config, Session
from scubadive.config import ModelSpec
from scubadive.platforms.base import MemoryPlatform

spec = ModelSpec(id="echo", provider="echo", extra={"reply": "move 10,20\nclick"})
platform = MemoryPlatform()
session = Session(spec, platform=platform, config=Config(models=[spec]))
results = session.send("click the thing")
print([(r.command.name, r.ok) for r in results])
print(platform.events)
```

## Repository map

| Path | Contents |
| --- | --- |
| `FINDINGS.md` | Reverse-engineering findings for the original macOS app |
| `rea-evidence/` | Raw RE artifacts (strings, reflection, Mach-O summary, xrefs, function index) |
| `docs/PROTOCOL.md` | Wire, command, and store contract reproduced by the package |
| `docs/ARCHITECTURE.md` | Implementation walkthrough |
| `scubadive/` | Clean-room package (`commands`, `executor`, `drawings`, `platforms/`, `models`, `session`, `store`, `protocol`, `codec`, `cli`, `server`) |
| `scubadive/tests/` | pytest suite (91 tests, offline) |
| `llm-wiki/` | LLM-oriented wiki (curated guides, generated references, `manifest.json`) |
| `site/` | Project site source and build script |
| `tools/build_wiki.py` | Regenerates the wiki's generated pages (`--check` for CI) |
| `tools/build_site.py` | Renders the project site from repository facts and the wiki |
| `tools/findrefs.py` | ARM64 code-reference scanner used during RE |
| `examples/config.toml` | Sample user-model configuration |

## Documentation

- [`llm-wiki/index.md`](llm-wiki/index.md): start here for the overview, agent
  guide, architecture, command language, models, platforms, recipes, glossary,
  and generated references (CLI, config, events, errors, symbols, schema, tests).
- [`docs/PROTOCOL.md`](docs/PROTOCOL.md): the observable contract.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): how the package is put together.
- [`FINDINGS.md`](FINDINGS.md): what was discovered in the original app.

## Development

```sh
python3 -m pytest scubadive/tests -q     # run tests
python3 -m compileall -q scubadive       # syntax check
python3 tools/build_wiki.py              # regenerate generated wiki pages
python3 tools/build_wiki.py --check      # fail if the wiki is stale
python3 tools/build_site.py              # rebuild site/dist
python3 tools/build_site.py --check      # fail if the site is stale
```

Generated wiki pages are rebuilt whenever CLI flags, config dataclasses, event
tuples, schema, error strings, or tests change.

## Scope and non-goals

This is a clean-room implementation of the observable behavior: command
language and semantics, desktop-control executor (holds, confirmation,
annotation dismissal), glass drawing/ink node model, the v1 event vocabulary,
task store snapshots, and the model/platform/session loop. WebRTC/audio
transport, native glass overlays, account auth/telemetry, and remote pairing
are out of scope (see `llm-wiki/overview.md`).

## License

MIT, see [`LICENSE`](LICENSE).
