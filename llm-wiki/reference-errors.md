# Reference: error strings

Every string literal passed to `raise` in the package, grouped by
module, with line numbers. These are the user-visible error strings
that the executor, parser, drawing store, protocol, and model layers
produce; tests assert many of them verbatim.

## `scubadive.cli`

- L90: `Native input requires --live. Omit --platform for rehearsal.`
- L94: `Select a native platform for --live or --vision.`
- L119: `For literal capture commands use exec --live --vision.`
- L163: `Configure a model or use --model echo for the offline demo.`
- L166: `The echo ID is reserved for the offline demo.`
- L174: `The echo demo cannot use live input or vision.`
- L176: `Live model actions require an interactive terminal for review.`
- L212: `A request is required.`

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
- L357: `Use down [left|right|middle].`
- L384: `Use {name} TEXT.`
- L399: `Duration must be a finite, non-negative number of milliseconds.`
- L408: `Duration must be a finite, non-negative number of milliseconds.`
- L412: `Duration must be a finite, non-negative number of milliseconds.`
- L416: `Use sleep or sleepMILLISECONDS.`
- L420: `Duration must be a finite, non-negative number of milliseconds.`
- L424: `Duration must be a finite, non-negative number of milliseconds.`
- L432: `Use sleep or sleepMILLISECONDS.`
- L439: `Use wait TIMESTAMP with one finite, nonnegative monotonic reference timestamp in seconds.`
- L445: `Use wait TIMESTAMP with one finite, nonnegative monotonic reference timestamp in seconds.`
- L449: `Use wait TIMESTAMP with one finite, nonnegative monotonic reference timestamp in seconds.`
- L453: `The wait timestamp is too large.`
- L461: `Use confirm MILLISECONDS X,Y with a positive duration.`
- L465: `Use confirm MILLISECONDS X,Y with a positive duration.`
- L469: `Use confirm MILLISECONDS X,Y with a positive duration.`
- L473: `Use confirm MILLISECONDS X,Y with absolute picture coordinates.`
- L483: `Use {name} X1,Y1,X2,Y2.`
- L486: `Use {name} X1,Y1,X2,Y2.`
- L490: `Use {name} X1,Y1,X2,Y2.`
- L492: `{name} requires integer picture coordinates.`
- L495: `{name} takes no arguments.`
- L501: `release takes no arguments and clears all holds.`
- L514: `Missing tint color.`
- L518: `Invalid color {tail[i + 1]!r}.`
- L522: `radius is nonnegative.`
- L526: `radius is nonnegative.`
- L528: `radius is nonnegative.`
- L532: `Missing drawing id.`
- L536: `Invalid drawing id {tail[i + 1]!r}.`
- L540: `Missing {t} color.`
- L544: `Invalid color {tail[i + 1]!r}.`
- L549: `Width and size must be positive finite numbers.`
- L553: `Width and size must be positive finite numbers.`
- L557: `Width and size must be positive finite numbers.`
- L562: `Missing text style.`
- L570: `Width and size must be positive finite numbers.`
- L574: `Width and size must be positive finite numbers.`
- L578: `Width and size must be positive finite numbers.`
- L583: `Missing font name.`
- L590: `Unknown drawing option {t!r}.`
- L599: `platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative.`
- L604: `platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative.`
- L610: `platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative.`
- L614: `platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative.`
- L643: `label X,Y ... : TEXT requires a coordinate pair.`
- L657: `Invalid color {t!r}.`
- L660: `Unknown label option {t!r}.`
- L665: `polyline X1,Y1 X2,Y2 ... [COLOR] [stroke COLOR] [width N] [id NAME]; at least two different points.`
- L673: `polyline X1,Y1 X2,Y2 ... [COLOR] [stroke COLOR] [width N] [id NAME]; at least two different points.`
- L685: `Unknown drawing command.`
- L689: `arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME].`
- L694: `arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME].`
- L700: `arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME].`
- L704: `Coordinates and circle radius must be inside the picture.`
- L720: `circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME].`
- L725: `circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME].`
- L731: `circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME].`
- L735: `Coordinates and circle radius must be inside the picture.`
- L771: `Invalid {name} coordinates.`
- L773: `line X1,Y1,X2,Y2 [COLOR] [stroke COLOR] [width N] [id NAME]; different endpoints inside the picture.`
- L777: `rect X1,Y1,X2,Y2 [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]; nonempty top-left to bottom-right inside the picture.`
- L790: `Unknown drawing command.`
- L804: `Unknown ink tool.`
- L809: `Use text1 [COLOR] [SIZE] X,Y:TEXT. Only text1 accepts text.`
- L814: `Start a label with X,Y:TEXT.`
- L818: `Start a label with X,Y:TEXT.`
- L822: `Start a label with X,Y:TEXT.`
- L829: `Use @1 to @10000 on pens, bg or erase.`
- L839: `Unexpected ink token {t!r}.`
- L841: `Unexpected ink token {t!r}.`
- L854: `Use @1 to @10000 on pens, bg or erase.`
- L873: `Unknown ink command {t!r}.`
- L876: `Use bg on [COLOR] or bg off for text backgrounds. Marker actions are move, down and up.`
- L880: `Use bg move [@SPEED] X,Y. Set color and width with bg down.`
- L886: `Use selection copy, selection cut or selection paste [X,Y].`
- L890: `Unknown ink tool.`
- L894: `Start with an absolute point.`
- L898: `Unknown ink tool.`
- L900: `Start with an absolute point.`
- L914: `Invalid command argument.`
- L920: `Expected a Scubadive app command.`
- L928: `{low} takes no arguments.`
- L948: `Use text TEXT.`
- L976: `Use task activate|dismiss|finish TASK_ID.`
- L984: `Unknown symbolic hotkey.`
- L988: `Missing hotkey.`
- L990: `Unexpected hotkey argument.`
- L1000: `Expected a Scubadive app command.`
- L1015: `Screenshot region must be inside the picture and have positive area.`
- L1021: `Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets.`
- L1027: `Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets.`
- L1032: `Use confirm MILLISECONDS X,Y with absolute picture coordinates.`
- L1038: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1044: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1050: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1055: `Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA.`
- L1061: `Coordinates and circle radius must be inside the picture.`
- L1074: `input exceeds {max_bytes}-byte limit`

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

- L146: `Skipped command without a current display picture.`
- L152: `Command interrupted by session close.`
- L160: `Executor stopped.`
- L165: `Screen capture requires --vision.`
- L168: `Unsupported Scubadive command {cmd.name}.`
- L257: `Mouse move must end within a display.`
- L258: `Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets.`
- L282: `Mouse button is already held.`
- L315: `Mouse button is already held.`
- L335: `Mouse button is already held.`
- L350: `Mouse button is not held.`
- L363: `{name} is unavailable in the current keyboard layout. Use text for literal text.`
- L367: `{name} is already held. Use release before tapping it.`
- L426: `Use release before text when any keys or modifiers are held.`
- L430: `Oversized text command.`
- L434: `Text input is unavailable on this platform.`
- L440: `Symbolic hotkeys are disabled on this platform.`
- L442: `Use release before a symbolic hotkey when keys or mouse buttons are held.`
- L474: `The confirm command requires the local Mac.`
- L476: `Use release before confirm.`
- L491: `Image clipboard is unavailable on this platform.`
- L496: `Invalid screenshot region.`
- L507: `Region capture is unavailable on this platform.`
- L512: `Capture dimensions do not match the requested picture.`
- L606: `Task commands require a session store.`
- L609: `A numeric task ID is required.`
- L617: `Unknown task action.`

## `scubadive.geometry`

- L52: `unknown color {token!r}`
- L60: `invalid drawing id {token!r}`
- L81: `invalid speed {token!r}`
- L88: `invalid number {token!r}`
- L94: `invalid {what} {token!r}`
- L107: `expected X,Y, got {token!r}`
- L112: `invalid relative coordinates {token!r}`

## `scubadive.models`

- L158: `model HTTP {exc.code}`
- L160: `model connection failed`
- L164: `unexpected model response`
- L178: `command model has no command`
- L201: `command model timed out`
- L203: `could not start command model`
- L205: `command model exited {proc.returncode}`
- L218: `script model has no callable`
- L241: `unknown model {model_id!r}`
- L255: `unknown model provider {spec.provider!r}`

## `scubadive.platforms.__init__`

- L72: `unknown platform {name!r}`

## `scubadive.platforms.base`

- L36: `Screenshot region needs four integer points`
- L39: `Screenshot region is outside the display or empty`
- L68: `Invalid PNG palette index`
- L73: `Invalid PNG screenshot`
- L75: `Unexpected screenshot dimensions`
- L81: `Unsupported PNG screenshot format`
- L84: `Indexed PNG row exceeds 1 MiB`
- L96: `Corrupt PNG screenshot`
- L98: `Invalid PNG chunk type`
- L103: `Duplicate PNG header`
- L107: `Invalid PNG palette`
- L111: `Invalid PNG chunk order`
- L118: `Corrupt PNG pixel data`
- L120: `Invalid PNG scanline filter`
- L123: `Excess PNG pixel data`
- L139: `Unknown critical PNG chunk`
- L141: `Incomplete PNG screenshot`
- L156: `Invalid PNG screenshot`

## `scubadive.platforms.linux`

- L128: `{args[0]} is not installed`
- L133: `{args[0]} failed or timed out`
- L135: `{args[0]} exited with status {result.returncode}`
- L167: `No active Wayland or X11 display`
- L180: `Invalid monitor geometry`
- L186: `Invalid Hyprland monitor data`
- L188: `No active Hyprland monitors`
- L203: `xrandr returned no active display`
- L213: `Unknown display`
- L227: `No screenshot available in dry run`
- L257: `Hyprland returned no pointer location`
- L262: `xdotool returned no pointer location`
- L270: `Hyprland rejected the pointer move`
- L299: `Wayland wheel scrolling is unsupported`
- L311: `Unsupported key {key!r}. Use text for literal text.`
- L336: `Symbolic hotkeys are unsupported on Linux`

## `scubadive.platforms.macos`

- L145: `macOS requires PyObjC Quartz`
- L149: `macOS denied Accessibility access for input`
- L158: `Quartz could not enumerate active displays`
- L171: `Unknown display`
- L185: `No screenshot available in dry run`
- L188: `macOS denied Screen Recording access`
- L192: `Quartz could not determine display scale`
- L223: `Quartz could not create a mouse event`
- L258: `Quartz could not create a wheel event`
- L265: `Unsupported key {key!r}. Use text for literal text.`
- L275: `Unsupported modifier {name!r}`
- L281: `Quartz could not create a keyboard event`
- L302: `Quartz could not create a text event`
- L309: `macOS symbolic hotkey bindings are unavailable`
- L324: `Image clipboard requires PyObjC AppKit`
- L328: `macOS could not write the PNG to the clipboard`

## `scubadive.platforms.wsl`

- L149: `Windows PowerShell is unavailable`
- L159: `PowerShell failed or timed out`
- L161: `PowerShell exited with status {proc.returncode}`
- L170: `Invalid Windows virtual screen geometry`
- L175: `Only the Windows virtual screen is available`
- L190: `No screenshot available in dry run`
- L266: `Unsupported key {key!r}. Use text for literal text.`
- L286: `Symbolic hotkeys are unsupported on Windows`

## `scubadive.protocol`

- L82: `oversized`
- L88: `invalid_json`
- L92: `oversized`
- L96: `invalid_json`
- L100: `invalid_event`
- L148: `invalid_event`

## `scubadive.records`

- L122: `Invalid action record at line {number}.`
- L127: `Empty action record.`

## `scubadive.server`

- L49: `Server closed.`
- L90: `Invalid request body`
- L93: `Expected an object`
- L208: `The HTTP engine supports memory input only.`
- L210: `The HTTP engine requires a loopback address.`

## `scubadive.session`

- L68: `Live model actions require a review callback.`
- L71: `Executor and session must use the same platform.`
- L73: `A capture-enabled executor requires vision=True.`
- L77: `Native platforms require live input or vision opt-in.`
- L81: `Native input requires live=True.`
- L119: `The echo demo cannot use live input or vision.`
- L187: `Scubadive session closed.`
- L218: `Expected a valid PNG observation.`
- L220: `Display changed. Start a new session.`
- L225: `max_steps must be positive.`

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
