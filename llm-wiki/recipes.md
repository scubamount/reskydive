# Recipes

## Rehearse a literal reply

Start in the checkout. Choose a new file each time. `--record` refuses to
overwrite an existing file.

```sh
python3 -m scubadive exec --platform memory --record two-clicks.jsonl 'circle 80,60,12 red\nclick 80,60\nclick 80,60'
python3 -m scubadive replay two-clicks.jsonl
```

`exec` and `parse` accept stdin or a string. If the string has no line breaks,
they expand literal `\n`. `parse` can show a valid prefix for diagnostics.
`exec` rejects a reply with a syntax error before sending any command.
An execution error can occur after earlier actions took effect.

## Models and permissions

```sh
python3 -m scubadive --config examples/config.toml models
python3 -m scubadive --config examples/config.toml run --model echo "rehearse"
python3 -m scubadive prompt --width 1920 --height 1080
```

The example `echo` always returns the same commands. For a real request,
configure your own server and select `--model local` instead. See
[model transports](models.md) for what leaves the process. With no prompt,
`run` reads one request per line. Enter `:quit` to stop. `--steps N` sets
a decision limit, not a success criterion. A failed step makes the turn fail
even if the model corrects it later.

### Changes for existing callers

- `exec`, `run` and `Session` now rehearse in memory by default. A platform
  setting alone never authorizes native input. Missing explicit config files
  are errors. With no configured models, use `run --model echo` for the demo.
- `run --live` requires an interactive terminal. Check the exact action and
  current target before typing `y`. A proposal must be one command. Holds,
  button-down, timed key presses, confirmation timers, sleep and wait are not
  accepted. A supplied executor must have no pending confirmation. If an input
  is held, only `release` or `hangup` can pass review. `echo` cannot use
  `--live` or `--vision`. `exec --live` is for trusted literal
  commands only. It does not ask again.
- `run --vision` shares a full display **before** review. Close sensitive
  windows first. Live review compares the pointer and display size before
  dispatch. With vision it also compares the captured PNG. A clock or visible
  review terminal can cause a conservative rejection. Without vision it cannot
  detect another window at the same coordinates. Neither check locks focus.
- To migrate Python code, pass `live=True` and a `review(command)` callback
  that returns `True` only on approval. `vision=True` enables capture.
  A caller-supplied `send(image=...)` is itself a request to share that PNG.
  The low-level `DesktopExecutor` sends directly to its supplied platform.
- On failure, inspect `session.last_error` even when the result list is empty.
  CLI failures exit nonzero. `stop` and `hangup` skip the rest of the batch.
  Call `close()` to cancel remaining commands and gesture steps. A call already
  inside the adapter can finish. The executor still attempts to release held
  keys and buttons. Callers own stores they supply.

## Python embedding

```python
from contextlib import closing
from scubadive import MemoryPlatform, ModelSpec, Session

screen = MemoryPlatform()
script = ModelSpec(id="demo", provider="echo", extra={
    "reply": "circle 80,60,12 red\nclick 80,60\nclick 80,60"
})
with closing(Session(script, platform=screen)) as session:
    session.send("rehearse")
    assert not session.last_error
    assert [r["effect"] for r in session.record] == ["local", "dismissed", "dispatched"]
    assert sum(e[0] == "click" for e in screen.events) == 1
```

A live integrator can pass `observe(result)` to check the receiving app after
input. Return `True` for a match, `False` for a mismatch or `None` when you
cannot tell. A mismatch stops the turn. `result.ok` covers execution only.
The standard CLI has no app observer, so its live input remains `unverified`.

## Reading a record

Each JSON line describes a proposed action by category. The `decision` says
whether Scubadive permitted, rejected or skipped it. The `effect` distinguishes
a local operation, dismissal, dispatch, failure, rejection or skip. `reason`
is a fixed code, never the raw error. `evidence` separates simulated actions
from observed, mismatched or unverified input. `none` means no such evidence.

If an action is interrupted, earlier results stay in the record. The attempted
action has `effect=failed` and `reason=interrupted`. It might already have
changed the app. Check the app before retrying. A final `release` row with
`reason=cleanup_error` means a key or button may still be down.

A record is a summary, not a screenshot, a restorable session or proof of origin.
`replay` only displays validated rows. It does not load a config or run commands.

## HTTP engine

Start the loopback server with the offline configuration:

```sh
python3 -m scubadive --config examples/config.toml serve
```

From a second terminal, create a session, submit one request and close it:

```python
import json
from urllib.request import Request, urlopen


def request(method, path, body=None):
    payload = json.dumps(body).encode() if body is not None else None
    req = Request("http://127.0.0.1:8765/v1/session" + path, payload,
                  {"Content-Type": "application/json"}, method=method)
    with urlopen(req, timeout=10) as response:
        return json.load(response)


path = "/" + request("POST", "", {})["id"]
try:
    reply = request("POST", path + "/input", {"text": "rehearse"})
    assert reply["ok"]
    print([row["effect"] for row in reply["record"]])
    assert request("GET", path + "/events")["events"]
    assert not request("GET", path + "/events")["events"]
finally:
    request("DELETE", path)
```

Expect `['local', 'dismissed', 'dispatched']`. The server does not authenticate
local clients. Use it on a trusted host only. `record` omits content, but
`results` and `events` can contain inputs and model replies. `--persist` on
`run` saves raw history to SQLite. Do not share those logs as recordings.

## Glass drawings and ink without a desktop

```python
from scubadive.commands import parse_commands
from scubadive.drawings import DrawingStore

reply = """\
rect 10,10,110,60 #FF0000 fill #00FF0040 id box
label 20,20 style headline id title : Hello
polyline 0,0 10,10 20,0
pen2 down 5,5
pen2 up 15,15
"""
cmds = parse_commands(reply)
store = DrawingStore()
for c in cmds:
    if c.name == "ink":
        store.apply_ink(c)
    else:
        store.apply_command(c)
print(store.find("box").bounding_box(), store.dismiss_at(50,30))
```

## Working with the task store

```python
from scubadive.store import TaskStore

store = TaskStore(":memory:")
t = store.create_task(title="Demo", request="do something")
store.set_note(0, "preferences.md", "prefer concise answers")
store.set_note(t.id, "notes.md", "task detail")
store.activate_task(t.id)
store.finish_task(t.id, reason="done")
print(store.snapshot()["revision"], store.list_notes())
```

## Protocol helpers

```python
from scubadive.protocol import computer_commands, WireEvent, MAX_EVENT_BYTES

ev = computer_commands([{"type": "move", "x": 1, "y": 2}])
raw = ev.encode()
assert len(raw) <= MAX_EVENT_BYTES
back = WireEvent.decode(raw)
```

## Codec helpers (optional ffmpeg)

```python
from scubadive import codec

assert codec.pcm_bytes_to_monotonic_ms(48000 * 2 * 2) == 1000.0
codec.require_stereo_48k(48000, 2)
units = codec.parse_annex_b(bytes([0, 0, 0, 1, 0x65, 0x88]), codec="avc")
print(codec.frame_tokens(1920, 1080))
```

## Verify changes

```sh
python3 -m pytest scubadive/tests -q
python3 -m compileall -q scubadive
python3 tools/build_wiki.py --check
python3 tools/build_site.py --check
```
