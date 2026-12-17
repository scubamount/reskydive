# Scubadive clean-room protocol contract

Section 1 documents the reference event vocabulary recovered from the original
app. It is not a list of implemented HTTP features. Section 2 describes the
command language. Sections 3 to 7 cover the current Python implementation.

## 1. Wire events ("Scubadive v1")

Events are UTF-8 JSON objects with a required `type` field; one event per
data-channel message, max 65,536 bytes. Optional fields: `event_id`,
`observed_at_ntp_ms`.

Client -> engine (`scubadive.protocol.CLIENT_EVENTS`):

| Event | Meaning |
| --- | --- |
| `input.text.append` | User submitted text (`text`). |
| `tool.result.submit` | Submit a tool result (`result`). |
| `computer.label.updated` | Label state changed. |
| `computer.safety.started` / `computer.safety.finished` | Safety checks. |
| `computer.inspect.started` | Inspect started. |
| `computer.input.nack` | Input rejected. |
| `telemetry.report` | Timing and token metrics (`client_monotonic`, `reasoning_tokens`, `frame_token_totals`, `annex_b_start_code_lengths`, ...). |
| `task.activate` / `task.dismiss` / `task.finish` | Task state changes (`taskID`, `reason`). |
| `memory.attachment.request` / `.unavailable` / `.chunk` | Attachment transfer. |
| `memory.history.request` | History fetch. |
| `canvas.list` | List attached canvases (max 32). |
| `annotations.clear` | Clear drawings and ink. |
| `audio_clear` | Clear audio buffer (also sent as `{"type":"audio_clear"}`). |

Engine -> client (`scubadive.protocol.SERVER_EVENTS`):

| Event | Meaning |
| --- | --- |
| `session.created` | Session accepted (`id`, `sdp`, ...). |
| `session.state_snapshot` | Task/state snapshot (`stateSnapshot`, `submissionID`, `history`, `stateCheckpoint`). |
| `session.history` | History pages. |
| `computer.commands` | Line-based desktop commands for the client to execute. |
| `computer.command.results` | Execution results (`commandType`, `command`, `ok`, `error`). |
| `memory.history.page` | History page chunk. |
| `session.closed` | Close code/reason. |

Error codes observed: `oversized`, `invalid_json`, `invalid_event`,
`unsupported_event`, `too_many_canvases`, `revision_conflict`,
`task_state_conflict`, `execution_failed`, `rate_limit_exceeded`.

### Limits

* Input command reply: **8192 bytes** (`input exceeds 8192-byte limit`).
* Wire event: **65,536 bytes**.
* Bootstrap snapshot: 8 MiB; offer: 10 MiB; task snapshot: 7 MiB.
* Canvas list: 32 entries.
* Notes: `permanent memory`, `task notes` stored as note files
  (`preferences.md`, `memory.md`, `task1/notes.md`).

## 2. Desktop command language

Line-based: *"Start each command on its own line. release takes no arguments
and clears all holds."* Coordinates are picture points (the model's picture
size); relative moves use explicit `+`/`-` signs.

### Pointer

```
move X,Y [SPEED]
move +DX,-DY [SPEED]
```

`SPEED` is a preset (`deliberate`, `balanced`, `fast`) or a finite rate >= 1
desktop point/second. Omit SPEED to use the current preset. Ordinary moves on
a local capture target use logarithmic timing calibrated to the presets at 600
points; timed moves with an explicit SPEED use distance / speed. Moves above
the fast rate happen immediately. Absolute coordinates must be inside the
picture; a relative move must end inside a display.

### Mouse

```
click [left|right|middle] [single|double|triple] [X,Y]
down [left|right|middle]
up [left|right|middle] [X,Y]
drag X1,Y1 X2,Y2 [left|right|middle] [SPEED]
scroll scrollDY[,scrollDX]
```

`scrollDY` / `scrollDX` are integer pixels. Zero on both axes sends no input.
Mouse buttons cannot be held twice
(`Mouse button is already held.`) and cannot be released when not held
(`Mouse button is not held.`). A plain left click dismisses the annotation under
the pointer (`Dismissed annotation.`).

### Keyboard

```
press KEY [MILLISECONDS]       # KEY may be a +-joined combo: command+c
hold KEY | hold left|right|middle
release                        # no arguments; clears all holds
text TEXT                      # requires no held keys/modifiers
hotkey KEY|SYMBOLIC
symbolic SYMBOLIC
```

`hotkey ctrl+k` parses as a key press. Before sending the first key, the
executor checks the whole chord for duplicates, held keys and unavailable
keys. Text input support does not imply support for a key code. Native
adapters reject symbolic hotkeys. The memory backend simulates these names:
`spotlight`, `spotlight_window`, `next_input_source`,
`previous_input_source`, `toggle_voice_over`, `focus_status_items`,
`toggle_dock_autohide`, `character_viewer`, `application_windows`,
`screenshot_region_to_clipboard`, `screenshot_region`, `screenshot_to_clipboard`,
`focus_application_window`, `decrease_contrast`, `increase_contrast`,
`toggle_zoom_smoothing`, `focus_next_control`, `toggle_full_keyboard_access`,
`focus_floating_window`, `focus_next_window`, `focus_menu_bar`, `focus_dock`,
`focus_toolbar`, `toggle_zoom`, `zoom_in`, `zoom_out`, `invert_screen`,
`screenshot`, `mission_control`, `show_desktop`, `look_up_word`, `space_left`,
`space_right`, `help`.

Errors: *" is already held. Use release before tapping it."*, *"Use release
before a symbolic hotkey when keys or mouse buttons are held."*, *"Use release
before text when any keys or modifiers are held."*, *"Symbolic hotkeys are
disabled on this platform."*

### Timing

```
sleep                  # no-op
sleepMILLISECONDS      # e.g. sleep250, sleepMilliseconds 250, sleep 250
wait TIMESTAMP         # finite, nonnegative monotonic seconds; guarded as "too large"
confirm MILLISECONDS X,Y
confirm cancel
```

`confirm` requires the local Mac (`The confirm command requires the local Mac.`),
a positive duration, absolute picture coordinates, and released holds
(`Use release before confirm.`).

### Screenshots

```
screenshot
screenshotToClipboard
screenshotRegion X1,Y1,X2,Y2
screenshotRegionToClipboard X1,Y1,X2,Y2
```

Native capture requires explicit permission. Full-display commands take no
arguments. Regions use two corners in whole picture points. A fractional
coordinate or extra argument invalidates the entire reply. The adapter receives
origin, width and height. A missing crop or clipboard helper is an error, not
permission to substitute the full display.
The memory simulator reports `simulated: true` and no PNG bytes.

### Glass drawings

```
platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]
rect    X1,Y1,X2,Y2 [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]
line    X1,Y1,X2,Y2 [COLOR] [stroke COLOR] [width N] [id NAME]
polyline X1,Y1 X2,Y2 ... [COLOR] [stroke COLOR] [width N] [id NAME]
circle  CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]
arc     CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME]
label   X,Y [COLOR] [style STYLE | size N] [font "NAME"] [emphasized] [id NAME] : TEXT
```

* `COLOR`: name, `#RRGGBB`, or `#RRGGBBAA`.
* `STYLE`: `largetitle`, `title1`, `title2`, `title3`, `headline`, `body`,
  `callout`, `subheadline`, `footnote`, `caption1`, `caption2`.
* Sizes and positions use picture points, like clicks. Scale PNG pixel
  coordinates to the picture size before drawing.
* `platter` corners must be nonempty (x2 > x1, y2 > y1); `rect` top-left to
  bottom-right; `circle`/`arc` radius > 0 and fully inside the picture; `line`
  endpoints must differ.
* `id` is `[A-Za-z0-9][A-Za-z0-9._:-]{0,255}` and unique across the desktop and
  canvases (`... exists on both the desktop and a canvas. Use unique drawing IDs.`).
* `clearAnnotations` clears drawings and ink; `canvas.list` returns up to 32
  canvas entries.

### Ink

```
pen2..pen7 [COLOR] [SIZE|@N] down|move|up X,Y ...
text1 [COLOR] [SIZE] X,Y:TEXT
eraser move X,Y ...
selection copy | cut | paste [X,Y]
bg on [COLOR] | bg off | bg move|down|up [X,Y]
```

Tool sizes are `@1` to `@10000`. `selection` requires a selected stroke before
copy/cut and nonempty clipboard before paste.

### Tasks / session

```
task activate|dismiss|finish TASK_ID [reason]
hangup | stop
inspect
```

Use an existing task ID, such as `2` or `task2`. The command updates the
session store. A literal executor without a store returns an error.

## 3. Reply handling

* `parse_reply` returns a diagnostic prefix and the first error. `exec` and
  `Session` reject the entire malformed batch. Blank or comment-only replies
  also fail. Lines starting with `# ` or three backticks are ignored.
* `exec` and `Session` enforce the smaller of `max_command_bytes` and
  `max_reply_bytes` on the UTF-8 reply. The default effective limit is 8192 bytes.
* An execution failure skips the rest of the batch. `stop` or `hangup` ends
  dispatch immediately. The executor tries to release all holds on error,
  stop and close. An unsuccessful release is an error, not a clean state.
* A live model must propose one self-contained command for review. A pending
  confirmation blocks it. Existing holds allow only `release` or `hangup`.
  The literal `exec --live` path has no second prompt. `run --vision` sends a
  full display before each decision, independently of permission to send input.
* `--record` writes ordered JSONL rows with `v`, `target`, `action`, `decision`,
  `effect`, `evidence` and `reason`. An app observer, not the model or a zero
  exit code, supplies `observed` or `mismatch`. Replay reads the summary only.
* `failed` with `reason=interrupted` marks an attempted command. It may have
  reached the application. Check the target before retrying. An automatic
  release that fails on exit adds a `release` row with `reason=cleanup_error`.

## 4. Models (user supplied)

`Config.models` entries (`ModelSpec`) with providers:

| Provider | Behaviour |
| --- | --- |
| `openai-compatible` | POST `<base_url>/chat/completions` (`messages`, `model`, `temperature`, optional image parts as `image_url` data URLs) |
| `command` | Run a local CLI command; JSON prompt object on stdin, reply text on stdout |
| `script` | In-process Python callable |
| `echo` | Offline deterministic replies (testing) |

With no configured model, the CLI requires explicit `run --model echo` for
the offline demo. The HTTP server needs a configured default. OpenAI-compatible
endpoints receive PNG data URLs. Command models get base64 PNG in the current
user message's `image` field. Without vision, sessions do not capture frames.
Observations must be non-interlaced PNGs. For indexed images, each packed row
can contain up to 1 MiB of pixel data. After reversing the row filter, every
pixel must refer to an entry in the image palette.

## 5. Local task store (`scubadive.store.TaskStore`)

SQLite schema modelled on `primary.sqlite3` v2: `state`, `pending`, `tasks`,
`files`, `file_task_refs`, `history_items`, `file_item_refs`, `history_blobs`,
`history_session`, plus `note_files`.

Task records are JSON: `id, title, state, request, created, changed,
activated, deactivated, last_accessed, hidden, source, submission_id, reason`.
States: `active`, `queued`, `done`. History item ids are
`session1/window0/item000002`.

## 6. HTTP engine (`scubadive.server`)

The engine accepts loopback connections only. It uses in-memory sessions and
simulated input. It has no authentication. Keep it on a trusted host. The
configured provider can still contact a server or invoke a trusted executable.
A client cannot enable capture, change the provider or grant input permissions.

| Method | Path | Body / response |
| --- | --- | --- |
| GET | `/health` | `{"ok": true, "platform": "..."}` |
| GET | `/v1/models` | `{"models": [...], "default": "..."}` |
| POST | `/v1/session` | `{}` -> `{"id": "..."}` |
| POST | `/v1/session/<id>/input` | `{"text": "...", "max_steps": 1}` -> `{"ok": true, "results": [...], "record": [...]}` |
| GET | `/v1/session/<id>/events` | drain `{"events": [...]}` |
| DELETE | `/v1/session/<id>` | close session |

Use JSON objects of at most 65,536 bytes. `text` must be nonblank and
`max_steps` is an optional integer from 1 to 32. A malformed request returns
400. Unknown sessions return 404. A stopped session or invalid observation
returns 409.
An empty, invalid or failed turn returns 422 with `ok: false`, `error`,
`results` and `record`. A provider failure can return 502. Both 409 and 502
include the current request's `record`. Check it before retrying: an earlier
step may have taken effect. A missing default model returns 503 at session
creation. HTTP 200 does not certify task completion.
`events` drains the queue on each read. It and `results` can contain raw text.

## 7. Platforms

`get_platform(name)` provides `macos`, `linux`, `windows`, `wsl` or `memory`.
`detect_platform()` considers `SCUBADIVE_PLATFORM`, the OS and WSL markers.
Selection is not a permissions check. `Session` and the CLI default to memory
input regardless of host detection. See the [platform guide](../llm-wiki/platforms.md).
