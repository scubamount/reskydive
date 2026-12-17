# Reference: error strings

Every string literal passed to `raise` in the package, grouped by
module, with line numbers. These are the user-visible error strings
that the executor, parser, drawing store, protocol, and model layers
produce; tests assert many of them verbatim.

## `scubadive.codec`

- L37: `Scubadive audio requires 48 kHz stereo PCM.`
- L47: `ffmpeg is required for Opus encoding`
- L85: `ffmpeg is required for Opus decoding`

## `scubadive.commands`

- L166: `Invalid quoting: {exc}`
- L173: `Invalid {what} {text!r}.`
- L177: `Invalid {what} {text!r}.`
- L184: `Missing {what}.`
- L191: `Choose left, right, or middle for a mouse button.`
- L197: `Duration must be a finite, non-negative number of milliseconds.`
- L203: `Duration must be a finite, non-negative number of milliseconds.`
- L207: `Duration must be a finite, non-negative number of milliseconds.`
- L218: `Use move X,Y [SPEED].`
- L222: `Use move X,Y with two finite coordinates. Absolute coordinates must be within the picture.`
- L230: `Move speed must be finite and at least 1 desktop point per second.`
- L254: `Unexpected click argument {t!r}.`
- L274: `For remote drags, hold the mouse button, move through intermediate waypoints, then release.`
- L279: `Use drag X1,Y1 X2,Y2 [left|right|middle].`
- L286: `Use scrollDY or scrollDY,DX with integer pixels.`
- L292: `Use scrollDY or scrollDY,DX with integer pixels.`
- L301: `Use scrollDY or scrollDY,DX with integer pixels.`
- L305: `Use scrollDY or scrollDY,DX with integer pixels.`
- L314: `Missing key.`
- L323: `Use press KEY [MILLISECONDS].`
- L331: `Unexpected press argument {toks[i]!r}.`
- L338: `Use hold KEY or hold left|right|middle.`
- L382: `Use {name} TEXT.`
- L397: `Duration must be a finite, non-negative number of milliseconds.`
- L406: `Duration must be a finite, non-negative number of milliseconds.`
- L410: `Duration must be a finite, non-negative number of milliseconds.`
- L414: `Use sleep or sleepMILLISECONDS.`
- L418: `Duration must be a finite, non-negative number of milliseconds.`
- L422: `Duration must be a finite, non-negative number of milliseconds.`
- L430: `Use sleep or sleepMILLISECONDS.`
- L437: `Use wait TIMESTAMP with one finite, nonnegative monotonic reference timestamp in seconds.`
- L443: `Use wait TIMESTAMP with one finite, nonnegative monotonic reference timestamp in seconds.`
- L447: `Use wait TIMESTAMP with one finite, nonnegative monotonic reference timestamp in seconds.`
- L451: `The wait timestamp is too large.`
- L459: `Use confirm MILLISECONDS X,Y with a positive duration.`
- L463: `Use confirm MILLISECONDS X,Y with a positive duration.`
- L467: `Use confirm MILLISECONDS X,Y with a positive duration.`
- L471: `Use confirm MILLISECONDS X,Y with absolute picture coordinates.`
- L481: `Use {name} X1,Y1,X2,Y2.`
- L484: `Use {name} X1,Y1,X2,Y2.`
- L488: `Use {name} X1,Y1,X2,Y2.`
- L495: `release takes no arguments and clears all holds.`
- L508: `Missing tint color.`
- L512: `Invalid color {tail[i + 1]!r}.`
- L516: `radius is nonnegative.`
- L520: `radius is nonnegative.`
- L522: `radius is nonnegative.`
- L526: `Missing drawing id.`
- L530: `Invalid drawing id {tail[i + 1]!r}.`
- L534: `Missing {t} color.`
- L538: `Invalid color {tail[i + 1]!r}.`
- L543: `Width and size must be positive finite numbers.`
- L547: `Width and size must be positive finite numbers.`
- L551: `Width and size must be positive finite numbers.`
- L556: `Missing text style.`
- L564: `Width and size must be positive finite numbers.`
- L568: `Width and size must be positive finite numbers.`
- L572: `Width and size must be positive finite numbers.`
- L577: `Missing font name.`
- L584: `Unknown drawing option {t!r}.`
- L593: `platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative.`
- L598: `platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative.`
- L604: `platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative.`
- L608: `platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative.`
- L637: `label X,Y ... : TEXT requires a coordinate pair.`
- L651: `Invalid color {t!r}.`
- L654: `Unknown label option {t!r}.`
- L659: `polyline X1,Y1 X2,Y2 ... [COLOR] [stroke COLOR] [width N] [id NAME]; at least two different points.`
- L667: `polyline X1,Y1 X2,Y2 ... [COLOR] [stroke COLOR] [width N] [id NAME]; at least two different points.`
- L679: `Unknown drawing command.`
- L683: `arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME].`
- L688: `arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME].`
- L694: `arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME].`
- L698: `Coordinates and circle radius must be inside the picture.`
- L714: `circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME].`
- L719: `circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME].`
- L725: `circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME].`
- L729: `Coordinates and circle radius must be inside the picture.`
- L765: `Invalid {name} coordinates.`
- L767: `line X1,Y1,X2,Y2 [COLOR] [stroke COLOR] [width N] [id NAME]; different endpoints inside the picture.`
- L771: `rect X1,Y1,X2,Y2 [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]; nonempty top-left to bottom-right inside the picture.`
- L784: `Unknown drawing command.`
- L798: `Unknown ink tool.`
- L803: `Use text1 [COLOR] [SIZE] X,Y:TEXT. Only text1 accepts text.`
- L808: `Start a label with X,Y:TEXT.`
- L812: `Start a label with X,Y:TEXT.`
- L816: `Start a label with X,Y:TEXT.`
- L823: `Use @1 to @10000 on pens, bg or erase.`
- L833: `Unexpected ink token {t!r}.`
- L835: `Unexpected ink token {t!r}.`
- L848: `Use @1 to @10000 on pens, bg or erase.`
- L867: `Unknown ink command {t!r}.`
- L870: `Use bg on [COLOR] or bg off for text backgrounds. Marker actions are move, down and up.`
- L874: `Use bg move [@SPEED] X,Y. Set color and width with bg down.`
- L880: `Use selection copy, selection cut or selection paste [X,Y].`
- L884: `Unknown ink tool.`
- L888: `Start with an absolute point.`
- L892: `Unknown ink tool.`
- L894: `Start with an absolute point.`
- L905: `Expected a Scubadive app command.`
- L931: `Use text TEXT.`
- L959: `Use task activate|dismiss|finish TASK_ID.`
- L968: `Unknown symbolic hotkey.`
- L972: `Missing hotkey.`
- L982: `Expected a Scubadive app command.`
- L999: `Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets.`
- L1005: `Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets.`
- L1010: `Use confirm MILLISECONDS X,Y with absolute picture coordinates.`
- L1016: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1022: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1028: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1033: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1039: `Coordinates and circle radius must be inside the picture.`
- L1060: `input exceeds 8192-byte limit`

## `scubadive.config`

- L112: `unknown model {wanted!r}`

## `scubadive.drawings`

- L164: `Canvas list exceeds 32 entries.`
- L206: `Unknown canvas {canvas_id!r}.`
- L215: `Unsupported drawing command {name!r}.`
- L222: `{cmd.id} exists on both the desktop and a canvas. Use unique drawing IDs.`
- L311: `Use bg on [COLOR] or bg off for text backgrounds. Marker actions are move, down and up.`
- L331: `Use bg move [@SPEED] X,Y. Set color and width with bg down.`
- L340: `Select ink before copying or cutting.`
- L344: `Select ink before copying or cutting.`
- L352: `Copy or cut ink on this display before pasting.`
- L371: `Start with an absolute point.`
- L384: `Finish the current stroke before starting another.`
- L391: `Start with an absolute point.`
- L399: `Start with an absolute point.`
- L417: `Unknown ink command {action!r}.`

## `scubadive.executor`

- L134: `Skipped command without a current display picture.`
- L143: `Unsupported Scubadive command {cmd.name}.`
- L217: `Mouse move must end within a display.`
- L218: `Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets.`
- L272: `Mouse button is already held.`
- L295: `Mouse button is already held.`
- L302: `Mouse button is not held.`
- L330: `{key} is unavailable in the current keyboard layout. Use text for literal text.`
- L335: `{name} is already held. Use release before tapping it.`
- L339: `{name} is already held. Use release before tapping it.`
- L343: `{key} is already held. Use release before tapping it.`
- L347: `{key} is already held. Use release before tapping it.`
- L364: `{key} is already held. Use release before tapping it.`
- L369: `{name} is already held. Use release before tapping it.`
- L403: `Use release before text when any keys or modifiers are held.`
- L407: `Oversized text command.`
- L411: `The remote keyboard layout is not available for text. Use text for literal characters.`
- L419: `Symbolic hotkeys are disabled. Enable them in Scubadive Settings for the local Mac.`
- L423: `Use release before a symbolic hotkey when keys or mouse buttons are held.`
- L454: `The confirm command requires the local Mac.`
- L456: `Use release before confirm.`

## `scubadive.geometry`

- L52: `unknown color {token!r}`
- L60: `invalid drawing id {token!r}`
- L81: `invalid speed {token!r}`
- L88: `invalid number {token!r}`
- L94: `invalid {what} {token!r}`
- L107: `expected X,Y, got {token!r}`
- L112: `invalid relative coordinates {token!r}`

## `scubadive.models`

- L160: `model HTTP {exc.code}: {detail}`
- L162: `model connection failed: {exc.reason}`
- L166: `unexpected model response: {payload!r}`
- L180: `command model has no command`
- L203: `command model failed: {exc}`
- L205: `command model exited {proc.returncode}: {proc.stderr.decode('utf-8', 'replace')[:500]}`
- L220: `script model has no callable`
- L243: `unknown model {model_id!r}`
- L257: `unknown model provider {spec.provider!r}`

## `scubadive.platforms.__init__`

- L72: `unknown platform {name!r}`

## `scubadive.platforms.linux`

- L328: `ydotool {args[0]} failed ({detail or 'exit ' + str(out.returncode)}). Is ydotoold running and is YDOTOOL_SOCKET set? See README: Linux setup.`
- L339: `xdotool {args[0]} failed ({detail or 'exit ' + str(out.returncode)}).`
- L422: `key {key!r} is unavailable in the current keyboard layout. Use text for literal text.`

## `scubadive.platforms.macos`

- L338: `key {key!r} is unavailable in the current keyboard layout. Use text for literal text.`

## `scubadive.platforms.wsl`

- L200: `key {key!r} is unavailable in the current keyboard layout. Use text for literal text.`

## `scubadive.protocol`

- L82: `oversized`
- L88: `invalid_json`
- L92: `oversized`
- L96: `invalid_json`
- L100: `invalid_event`
- L148: `invalid_event`

## `scubadive.session`

- L143: `Scubadive session closed.`

## `scubadive.store`

- L250: `Invalid task ID {task_id}.`
- L266: `Invalid task ID {task_id}.`
- L277: `Invalid task ID {task_id}.`

## Constant tables and limits

| Constant | Value |
| --- | --- |
| `geometry.SPEED_PRESETS` | `deliberate, balanced, fast` |
| `commands.TEXT_STYLES` | `largetitle, title1, title2, title3, headline, body, callout, subheadline, footnote, caption1, caption2` |
| `commands.SYMBOLIC_HOTKEYS` | `spotlight, spotlight_window, next_input_source, previous_input_source, toggle_voice_over, focus_status_items, toggle_dock_autohide, character_viewer, application_windows, screenshot_region_to_clipboard, screenshot_region, screenshot_to_clipboard, focus_application_window, decrease_contrast, increase_contrast, toggle_zoom_smoothing, focus_next_control, toggle_full_keyboard_access, focus_floating...` |
| `commands.MOUSE_BUTTONS` | `left, right, middle` |
| `commands.INK_TOOLS` | `pen2, pen3, pen4, pen5, pen6, pen7, selection, text1, eraser` |
| `drawings.MAX_CANVASES` | `32` |
| `protocol.MAX_EVENT_BYTES` | `65536` |
