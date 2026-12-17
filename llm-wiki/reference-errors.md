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
- L628: `label X,Y ... : TEXT requires a coordinate pair.`
- L642: `Invalid color {t!r}.`
- L645: `Unknown label option {t!r}.`
- L650: `polyline X1,Y1 X2,Y2 ... [COLOR] [stroke COLOR] [width N] [id NAME]; at least two different points.`
- L658: `polyline X1,Y1 X2,Y2 ... [COLOR] [stroke COLOR] [width N] [id NAME]; at least two different points.`
- L670: `Unknown drawing command.`
- L674: `arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME].`
- L679: `arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME].`
- L685: `arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME].`
- L689: `Coordinates and circle radius must be inside the picture.`
- L705: `circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME].`
- L710: `circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME].`
- L716: `circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME].`
- L720: `Coordinates and circle radius must be inside the picture.`
- L756: `Invalid {name} coordinates.`
- L758: `line X1,Y1,X2,Y2 [COLOR] [stroke COLOR] [width N] [id NAME]; different endpoints inside the picture.`
- L762: `rect X1,Y1,X2,Y2 [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]; nonempty top-left to bottom-right inside the picture.`
- L775: `Unknown drawing command.`
- L789: `Unknown ink tool.`
- L795: `Start a label with X,Y:TEXT.`
- L799: `Start a label with X,Y:TEXT.`
- L806: `Use @1 to @10000 on pens, bg or erase.`
- L816: `Unexpected ink token {t!r}.`
- L818: `Unexpected ink token {t!r}.`
- L831: `Use @1 to @10000 on pens, bg or erase.`
- L850: `Unknown ink command {t!r}.`
- L853: `Use bg on [COLOR] or bg off for text backgrounds. Marker actions are move, down and up.`
- L857: `Use bg move [@SPEED] X,Y. Set color and width with bg down.`
- L863: `Use selection copy, selection cut or selection paste [X,Y].`
- L867: `Unknown ink tool.`
- L871: `Start with an absolute point.`
- L875: `Unknown ink tool.`
- L877: `Start with an absolute point.`
- L888: `Expected a Scubadive app command.`
- L938: `Use task activate|dismiss|finish TASK_ID.`
- L947: `Unknown symbolic hotkey.`
- L951: `Missing hotkey.`
- L961: `Expected a Scubadive app command.`
- L978: `Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets.`
- L984: `Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets.`
- L989: `Use confirm MILLISECONDS X,Y with absolute picture coordinates.`
- L995: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1001: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1007: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1012: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1018: `Coordinates and circle radius must be inside the picture.`
- L1039: `input exceeds 8192-byte limit`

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

- L135: `Skipped command without a current display picture.`
- L144: `Unsupported Scubadive command {cmd.name}.`
- L223: `Mouse move must end within a display.`
- L224: `Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets.`
- L276: `Mouse button is already held.`
- L299: `Mouse button is already held.`
- L306: `Mouse button is not held.`
- L334: `{key} is unavailable in the current keyboard layout. Use text for literal text.`
- L339: `{name} is already held. Use release before tapping it.`
- L343: `{name} is already held. Use release before tapping it.`
- L347: `{key} is already held. Use release before tapping it.`
- L351: `{key} is already held. Use release before tapping it.`
- L371: `{key} is already held. Use release before tapping it.`
- L376: `{name} is already held. Use release before tapping it.`
- L410: `Use release before text when any keys or modifiers are held.`
- L414: `Oversized text command.`
- L418: `The remote keyboard layout is not available for text. Use text for literal characters.`
- L426: `Symbolic hotkeys are disabled. Enable them in Scubadive Settings for the local Mac.`
- L430: `Use release before a symbolic hotkey when keys or mouse buttons are held.`
- L461: `The confirm command requires the local Mac.`
- L463: `Use release before confirm.`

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

- L378: `key {key!r} is unavailable in the current keyboard layout. Use text for literal text.`

## `scubadive.platforms.macos`

- L338: `key {key!r} is unavailable in the current keyboard layout. Use text for literal text.`

## `scubadive.platforms.wsl`

- L201: `key {key!r} is unavailable in the current keyboard layout. Use text for literal text.`

## `scubadive.protocol`

- L82: `oversized`
- L88: `invalid_json`
- L92: `oversized`
- L96: `invalid_json`
- L100: `invalid_event`
- L148: `invalid_event`

## `scubadive.session`

- L152: `Scubadive session closed.`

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
