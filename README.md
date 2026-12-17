# Scubadive

**Give your AI a desktop.** Connect your own model to the mouse, keyboard
and screen through Python. For apps without an API, your model can propose
commands using the same menus and dialogs you use.

![Scubadive highlights Export in a simulated report editor.](site/assets/og-card.png)

[Project site](https://scubamount.github.io/scubadive/) · [Command language](llm-wiki/command-language.md) · [Python and HTTP examples](llm-wiki/recipes.md)

## Try the export walkthrough

Open [the local site](site/dist/index.html) in a browser. The desktop cycles
through an export, a guide to the chart tool and a test of the Cancel button.
Choose **Pause** to inspect a step. With reduced motion enabled, choose **Play**
to start. Select **Watch it work** and scroll to follow the export from the
File menu to Documents. The examples do not access your files or call a model.

From a checkout with Python 3.11 or newer, run the same input commands:

```sh
python3 -m scubadive exec --platform memory 'move 92,60\nclick 92,60\nclick 126,165\nclick 296,165\ntext Reef survey\nclick 431,252\nclick 552,73'
```

Each line reports `dispatched` with `simulated` evidence. The CLI records
input events in memory. Only the site demo adds a simulated editor and folder.
No PDF is written. See [recipes](llm-wiki/recipes.md) for recording and replay.

## Choose what runs

**Literal commands.** `exec` reads commands from an argument or stdin. It
rehearses them in memory by default. `parse` shows the parsed commands without
executing them. `python3 -m pip install .` installs the `scubadive` command.

**A model.** The [example config](examples/config.toml) defaults to `echo`,
a fixed reply that ignores the request. Put `--config` before the subcommand.

```sh
python3 -m scubadive --config examples/config.toml models
python3 -m scubadive --config examples/config.toml run --model echo "rehearse"
```

To try your own model, set `base_url` and `model` to match a running
OpenAI-compatible server. This request sends text to that server. It still
uses a simulated mouse.

```sh
python3 -m scubadive --config examples/config.toml run --model local "Move to 80,60 and inspect the pointer."
```

**Python.** Swap the fixed reply for a [provider](llm-wiki/models.md) or a
Python object with `complete(messages)`. Test the receiving side separately:

```python
from contextlib import closing
from scubadive import MemoryPlatform, ModelSpec, Session

screen = MemoryPlatform()
script = ModelSpec(id="demo", provider="echo", extra={
    "reply": "move 92,60\nclick 92,60"
})
with closing(Session(script, platform=screen)) as session:
    session.send("Find and open File")
    assert not session.last_error
    assert screen.events[-1] == ("click", "left", 1, 92, 60)
```

## Before using a desktop

| Option | What it permits |
| --- | --- |
| `run --vision` | Sends the full display to the selected model before each decision. Input stays simulated unless you also select `--live`. |
| `run --live` | Asks for approval in a terminal before each self-contained command. No automatic screenshots without `--vision`. |
| `exec --live` | Sends your literal commands directly, without a review prompt. Do not pipe model output here. Add `--vision` for capture commands. |
| `serve` | Accepts local HTTP requests. Only simulated input. Its configured provider can still receive requests. |

`dispatched` means the adapter accepted the action. It does not prove an app
changed. The [platform guide](llm-wiki/platforms.md) separates installation,
helper checks and native tests for Linux, macOS, Windows and WSL.

Only the `--record` file omits prompts, typed content, coordinates and images.
The terminal, HTTP results, events and optional `--persist` history can contain
private text. See [review limits and migration notes](llm-wiki/recipes.md).

## Development

To reuse the four scroll scenes as a 12-second [HyperFrames composition](https://hyperframes.heygen.com/developers/overview),
run `python3 tools/export_walkthrough.py export.html` with a new output path.
The HTML embeds the illustration and fonts. Preview it in a browser or load it
in a HyperFrames host with the runtime enabled to seek between scenes. The
site uses native scrolling and needs no player or network request for playback.

Install `pytest` for tests. The Python core uses the standard library. Native
input and capture have separate dependencies.

```sh
python3 -m pytest scubadive/tests -q
python3 -m compileall -q scubadive
python3 tools/build_wiki.py --check
python3 tools/build_site.py --check
```

After changing the source or guides, run both generators without `--check`,
wiki first. The [wiki index](llm-wiki/index.md) links to the generated CLI,
configuration, error, event, schema and test references.

## Origins and scope

Scubadive is a clean-room Python implementation of a desktop command language.
The [research notes](FINDINGS.md) and [evidence](rea-evidence/) describe the
original app. The [protocol](docs/PROTOCOL.md) and [architecture](docs/ARCHITECTURE.md)
describe this package. Drawings are data, not native overlays. There is no
microphone, WebRTC session, sign-in or remote pairing.

## License

MIT, see [`LICENSE`](LICENSE).
