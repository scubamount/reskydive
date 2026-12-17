# Command language

The model replies with **one desktop command per line**. Parser and validator
live in `scubadive/commands.py`; geometry helpers in `scubadive/geometry.py`;
execution in `scubadive/executor.py`.

Rules:

- `Start each command on its own line. release takes no arguments and clears all holds.`
- Blank lines, lines starting with `# `, and ``` fence lines are ignored.
- `exec` and `run` default to **8192 bytes** per reply. The smaller of
  `max_command_bytes` and `max_reply_bytes` sets the limit. `parse_commands`
  has no byte limit unless the caller supplies one.
- A syntax error rejects the entire batch. Runtime failure or `stop` skips the
  remaining commands and triggers release of held inputs. A failed release
  stops the executor and leaves the input tracked.
- Coordinates are picture points; picture = current screen size in points.
- Relative coordinates use explicit signs (`+`/`-`) on either coordinate.
- COLORS: names (`black white red green blue yellow orange purple pink gray
  grey brown cyan magenta clear`) or `#RRGGBB` / `#RRGGBBAA` (normalized to
  `#RRGGBBAA`).
- SPEED presets: `deliberate` (600 pt/s), `balanced` (1200), `fast` (3000),
  or a finite rate >= 1 pt/s.

## Pointer

| Command | Notes |
| --- | --- |
| `move X,Y [SPEED]` | Absolute; must be inside the picture |
| `move +DX,-DY [SPEED]` | Relative end position must stay on the display (`Mouse move must end within a display.`) |
| `click [left\|right\|middle] [single\|double\|triple] [X,Y]` | `X,Y` moves first |
| `down [left\|right\|middle]` | Hold a mouse button |
| `up [left\|right\|middle] [X,Y]` | Check that the button is held, move to the optional final point, then release |
| `drag X1,Y1 X2,Y2 ... [left\|right\|middle] [SPEED]` | Down at start, move through points, up |
| `scroll DY[,DX]` | Integer pixels. Zero on both axes is a local no-op. |

Timing: explicit SPEED → `distance/speed*1000` ms; speed > 3000 or preset
`fast` → immediate; presets otherwise logarithmic calibrated at 600 points
(`base * log1p(distance/600)/ln(2)`).

Plain **left single click** on a drawing: dismisses the annotation under the
pointer, returns `{"dismissed": [...], "message": "Dismissed annotation."}`
and does not click the OS.

Errors: `Mouse button is already held.`, `Mouse button is not held.`,
`Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets.`

## Keyboard

| Command | Notes |
| --- | --- |
| `press KEY [MILLISECONDS]` | `KEY` may be a `+` combo (`command+c`). A duration delays key-up. Live model review accepts untimed presses only. |
| `hold KEY` / `hold left\|right\|middle` | Hold key, modifier, or mouse button (stays command name `hold`, `action="mouse"` for buttons) |
| `release` | No args; clears all holds |
| `text TEXT` | Literal text; needs released holds; >8192 bytes -> `Oversized text command.` |
| `hotkey KEY\|SYMBOLIC` | Combo press or symbolic hotkey |
| `symbolic SYMBOLIC` | Symbolic hotkey |

`press` and `hold` check all keys in a chord before sending any key. A repeated
key or an unsupported key rejects the chord, including its modifiers.

Symbolic hotkeys are simulated only: `spotlight, spotlight_window, next_input_source,
previous_input_source, toggle_voice_over, focus_status_items,
toggle_dock_autohide, character_viewer, application_windows,
screenshot_region_to_clipboard, screenshot_region, screenshot_to_clipboard,
focus_application_window, decrease_contrast, increase_contrast,
toggle_zoom_smoothing, focus_next_control, toggle_full_keyboard_access,
focus_floating_window, focus_next_window, focus_menu_bar, focus_dock,
focus_toolbar, toggle_zoom, zoom_in, zoom_out, invert_screen, screenshot,
mission_control, show_desktop, look_up_word, space_left, space_right, help`.

Hold errors: `"<key> is already held. Use release before tapping it."`,
`Use release before text when any keys or modifiers are held.`,
`Use release before a symbolic hotkey when keys or mouse buttons are held.`,
`Symbolic hotkeys are disabled on this platform.`

## Timing / confirmation

| Command | Notes |
| --- | --- |
| `sleep` | No-op (`{"duration_ms": 0.0, "noop": true}`) |
| `sleep N` / `sleepN` / `sleepMilliseconds N` | Sleep N milliseconds |
| `wait TIMESTAMP` | Monotonic seconds; too large -> `The wait timestamp is too large.` |
| `confirm MILLISECONDS X,Y` | Local Mac only; sets a pending confirmation reviewed by the next `click` |
| `confirm cancel` | Dismiss pending confirmation |

`confirm` errors: `The confirm command requires the local Mac.`,
`Use release before confirm.`; parser error: `Use confirm MILLISECONDS X,Y with a positive duration.`
While a confirmation is pending, a `click` before the deadline returns
`{"confirmation": "pending"}`; after the deadline it moves to the confirm
point and clicks (`"completed"`).

## Screenshots

`screenshot`, `screenshotToClipboard`, `screenshotRegion X1,Y1,X2,Y2`,
`screenshotRegionToClipboard X1,Y1,X2,Y2`. Result detail includes
`index`, `bytes`, `display_id`, `simulated`, optional `region` / `to_clipboard`.
Memory capture has no pixels. Native capture needs explicit permission.
Full-display commands reject arguments. Regions require integer corners,
positive area and a rectangle inside the display.

## Glass drawings

| Command | Syntax |
| --- | --- |
| platter | `platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]` (nonempty rect, radius >= 0) |
| rect | `rect X1,Y1,X2,Y2 [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]` |
| line | `line X1,Y1,X2,Y2 [COLOR] [stroke COLOR] [width N] [id NAME]` (endpoints differ) |
| polyline | `polyline X1,Y1 X2,Y2 ... [COLOR] [stroke COLOR] [width N] [id NAME]` (>=2 distinct points) |
| circle | `circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]` |
| arc | `arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME]` |
| label | `label X,Y [COLOR] [style STYLE \| size N] [font "NAME"] [emphasized] [id NAME] : TEXT` |

STYLE: `largetitle, title1, title2, title3, headline, body, callout,
subheadline, footnote, caption1, caption2`. ID regex:
`[A-Za-z0-9][A-Za-z0-9._:-]{0,255}`. IDs are unique across desktop and
canvases; re-using an id on the same canvas updates the node, on another
canvas raises `... exists on both the desktop and a canvas. Use unique drawing IDs.`
`circle`/`arc` must fit inside the picture (`center ± radius`).
`clearAnnotations` (or `annotations.clear`) clears nodes and ink and returns
`User cleared desktop shapes, labels and ink. Tools reset. Start with absolute coordinates.`
`canvas.list` (or `canvasList`) returns up to 32 canvases.

## Ink

```
pen2..pen7 [COLOR] [SIZE|@N] down|move|up X,Y ...
text1 [COLOR] [SIZE] X,Y:TEXT
eraser move X,Y ...
selection copy | cut | paste [X,Y]
bg on [COLOR] | bg off | bg move|down|up [X,Y]
```

Sizes are `@1`..`@10000`. Selection errors: `Select ink before copying or
cutting.`, `Copy or cut ink on this display before pasting.` Strokes errors:
`Start with an absolute point.`, `Finish the current stroke before starting another.`

## Tasks / session

| Command | Effect |
| --- | --- |
| `task activate\|dismiss\|finish TASK_ID [reason]` | Updates an existing task in the session store or fails |
| `hangup` / `stop` | Releases holds, skips later commands and ends the session loop |
| `inspect` | Returns pointer, held keys/modifiers/buttons, drawing count |

## Parse vs validate

- `parse_command(line)` -> `Command`; raises `CommandError` (e.g.
  `Expected a Scubadive app command.`, `Use move X,Y [SPEED].`).
- `validate_command(cmd, picture)` -> checks bounds; `None` picture skips.
- `parse_commands(text, picture=None, max_bytes=None)` strict; raises. Set a limit explicitly.
- `parse_reply(text, picture=None, max_bytes=8192)` lenient; returns
  `(commands, first_error)` and stops at the first bad line.
- `cli.cmd_parse --strict` uses the strict path; `--width/--height` enable
  picture validation.

See `reference-errors.md` for the exhaustive literal error list.
