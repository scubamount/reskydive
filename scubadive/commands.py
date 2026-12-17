"""The Scubadive desktop command language (parser + validator).

The language is line-based: "Start each command on its own line. release takes
no arguments and clears all holds." This module parses a model reply into
Command objects. It is pure (no I/O) so it can be unit-tested and reused by
the executor and the HTTP server.

Coordinates are "picture coordinates" in points; relative offsets are written
with an explicit sign, e.g. `move +20,-5`.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field
from typing import Optional

from .geometry import (
    Picture,
    parse_color,
    parse_coord_pair,
    parse_identifier,
    parse_int,
    parse_number,
    parse_speed,
)

TEXT_STYLES = (
    "largetitle",
    "title1",
    "title2",
    "title3",
    "headline",
    "body",
    "callout",
    "subheadline",
    "footnote",
    "caption1",
    "caption2",
)
DRAWING_NAMES = ("rect", "line", "circle", "polyline", "label", "platter", "arc")
MOUSE_BUTTONS = ("left", "right", "middle")
INK_TOOLS = (
    "pen2",
    "pen3",
    "pen4",
    "pen5",
    "pen6",
    "pen7",
    "selection",
    "text1",
    "eraser",
)

# macOS symbolic hotkey names the app knows about (Carbon `symbolicHotKeys`).
SYMBOLIC_HOTKEYS = (
    "spotlight",
    "spotlight_window",
    "next_input_source",
    "previous_input_source",
    "toggle_voice_over",
    "focus_status_items",
    "toggle_dock_autohide",
    "character_viewer",
    "application_windows",
    "screenshot_region_to_clipboard",
    "screenshot_region",
    "screenshot_to_clipboard",
    "focus_application_window",
    "decrease_contrast",
    "increase_contrast",
    "toggle_zoom_smoothing",
    "focus_next_control",
    "toggle_full_keyboard_access",
    "focus_floating_window",
    "focus_next_window",
    "focus_menu_bar",
    "focus_dock",
    "focus_toolbar",
    "toggle_zoom",
    "zoom_in",
    "zoom_out",
    "invert_screen",
    "screenshot",
    "mission_control",
    "show_desktop",
    "look_up_word",
    "space_left",
    "space_right",
    "help",
)

SCREENSHOT_COMMANDS = {
    "screenshot": "screenshot",
    "screenshottoclipboard": "screenshotToClipboard",
    "screenshotregion": "screenshotRegion",
    "screenshotregiontoclipboard": "screenshotRegionToClipboard",
}

# Max wait timestamp (seconds on the monotonic clock); guards "too large".
MAX_WAIT_SECONDS = 86400.0


class CommandError(ValueError):
    """A reply line could not be parsed or failed validation."""


@dataclass
class Command:
    name: str
    raw: str = ""
    duration_ms: float = 0.0
    # coordinates
    x: Optional[float] = None
    y: Optional[float] = None
    relative: bool = False
    points: list[tuple[float, float]] = field(default_factory=list)
    speed: Optional[float] = None
    # mouse / keyboard
    button: str = "left"
    modifiers: list[str] = field(default_factory=list)
    key: str = ""
    text: str = ""
    count: int = 1
    # scroll
    scroll_dy: int = 0
    scroll_dx: int = 0
    # drawing
    tint: Optional[str] = None
    color: Optional[str] = None
    fill: Optional[str] = None
    stroke: Optional[str] = None
    width: Optional[float] = None
    radius: Optional[float] = None
    style: str = ""
    font: str = ""
    emphasized: bool = False
    id: str = ""
    label_text: str = ""
    cx: Optional[float] = None
    cy: Optional[float] = None
    start_angle: Optional[float] = None
    end_angle: Optional[float] = None
    # wait / confirm / misc
    timestamp: float = 0.0
    cancel: bool = False
    task_id: str = ""
    reason: str = ""
    # ink
    tool: str = ""
    action: str = ""
    ink_color: Optional[str] = None
    ink_size: Optional[float] = None
    ink_points: list[tuple[float, float]] = field(default_factory=list)
    ink_text: str = ""


# Low-level token helpers


def _tokens(line: str) -> list[str]:
    try:
        return shlex.split(line)
    except ValueError as exc:  # unbalanced quotes
        raise CommandError(f"Invalid quoting: {exc}") from exc


def _parse_size_pair(text: str, what: str = "coordinates") -> tuple[float, float]:
    """Parse `A,B` with finite numbers."""
    parts = text.split(",")
    if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
        raise CommandError(f"Invalid {what} {text!r}.")
    try:
        return parse_number(parts[0]), parse_number(parts[1])
    except ValueError as exc:
        raise CommandError(f"Invalid {what} {text!r}.") from exc


def _consume_point(
    tokens: list[str], i: int, what: str = "coordinates"
) -> tuple[tuple[float, float], int]:
    if i >= len(tokens):
        raise CommandError(f"Missing {what}.")
    x, y = _parse_size_pair(tokens[i], what)
    return (x, y), i + 1


def _parse_button(token: str) -> str:
    if token not in MOUSE_BUTTONS:
        raise CommandError("Choose left, right, or middle for a mouse button.")
    return token


def _parse_duration_ms(tokens: list[str], i: int) -> tuple[float, int]:
    if i >= len(tokens):
        raise CommandError(
            "Duration must be a finite, non-negative number of milliseconds."
        )
    try:
        v = parse_number(tokens[i])
    except ValueError as exc:
        raise CommandError(
            "Duration must be a finite, non-negative number of milliseconds."
        ) from exc
    if v < 0 or v != v:
        raise CommandError(
            "Duration must be a finite, non-negative number of milliseconds."
        )
    return v, i + 1


# Per-command parsers


def _parse_move(toks: list[str], raw: str) -> Command:
    if len(toks) not in (2, 3):
        raise CommandError("Use move X,Y [SPEED].")
    try:
        mode, x, y = parse_coord_pair(toks[1])
    except ValueError as exc:
        raise CommandError(
            "Use move X,Y with two finite coordinates. Absolute coordinates must be within the picture."
        ) from exc
    cmd = Command("move", raw=raw, x=x, y=y, relative=(mode == "rel"))
    if len(toks) >= 3:
        try:
            cmd.speed = parse_speed(toks[2])
        except ValueError as exc:
            raise CommandError(
                "Move speed must be finite and at least 1 desktop point per second."
            ) from exc
    return cmd


def _parse_click(toks: list[str], raw: str) -> Command:
    cmd = Command("click", raw=raw)
    i = 1
    while i < len(toks):
        t = toks[i]
        low = t.lower()
        if low in MOUSE_BUTTONS:
            cmd.button = low
        elif low in ("single", "double", "triple"):
            cmd.count = {"single": 1, "double": 2, "triple": 3}[low]
        elif low.isdigit() and low in ("1", "2", "3"):
            cmd.count = int(low)
        elif "," in t:
            mode, x, y = parse_coord_pair(t)
            cmd.x, cmd.y, cmd.relative = x, y, mode == "rel"
        elif low in ("at",):
            pass
        else:
            raise CommandError(f"Unexpected click argument {t!r}.")
        i += 1
    return cmd


def _parse_drag(toks: list[str], raw: str) -> Command:
    cmd = Command("drag", raw=raw)
    i = 1
    while i < len(toks):
        t = toks[i]
        low = t.lower()
        if low in MOUSE_BUTTONS:
            cmd.button = low
        elif "," in t:
            x, y = _parse_size_pair(t, "drag coordinates")
            cmd.points.append((x, y))
        else:
            try:
                cmd.speed = parse_speed(t)
            except ValueError as exc:
                raise CommandError(
                    "For remote drags, hold the mouse button, move through intermediate waypoints, then release."
                ) from exc
        i += 1
    if len(cmd.points) < 2:
        raise CommandError("Use drag X1,Y1 X2,Y2 [left|right|middle].")
    cmd.x, cmd.y = cmd.points[0]
    return cmd


def _parse_scroll(toks: list[str], raw: str) -> Command:
    if len(toks) != 2:
        raise CommandError("Use scrollDY or scrollDY,DX with integer pixels.")
    parts = toks[1].split(",")
    if len(parts) == 1:
        try:
            dy = parse_int(parts[0], "scrollDY")
        except ValueError as exc:
            raise CommandError(
                "Use scrollDY or scrollDY,DX with integer pixels."
            ) from exc
        return Command("scroll", raw=raw, scroll_dy=dy, scroll_dx=0)
    if len(parts) == 2:
        try:
            dy = parse_int(parts[0], "scrollDY")
            dx = parse_int(parts[1], "scrollDX")
        except ValueError as exc:
            raise CommandError(
                "Use scrollDY or scrollDY,DX with integer pixels."
            ) from exc
        return Command("scroll", raw=raw, scroll_dy=dy, scroll_dx=dx)
    raise CommandError("Use scrollDY or scrollDY,DX with integer pixels.")


_KEY_SPLIT = re.compile(r"[+ ]")


def _parse_key_combo(token: str) -> tuple[str, list[str]]:
    parts = [p for p in _KEY_SPLIT.split(token) if p]
    if not parts:
        raise CommandError("Missing key.")
    key = parts[-1].lower()
    mods = [p.lower() for p in parts[:-1]]
    return key, mods


def _parse_press(toks: list[str], raw: str) -> Command:
    cmd = Command("press", raw=raw)
    if len(toks) < 2:
        raise CommandError("Use press KEY [MILLISECONDS].")
    key, mods = _parse_key_combo(toks[1])
    cmd.key = key
    cmd.modifiers = mods
    i = 2
    if i < len(toks):
        cmd.duration_ms, i = _parse_duration_ms(toks, i)
    if i != len(toks):
        raise CommandError(f"Unexpected press argument {toks[i]!r}.")
    return cmd


def _parse_hold(toks: list[str], raw: str) -> Command:
    cmd = Command("hold", raw=raw)
    if len(toks) != 2 and not (len(toks) == 3 and toks[1].lower() == "mouse"):
        raise CommandError("Use hold KEY or hold left|right|middle.")
    t = toks[1].lower()
    if t in MOUSE_BUTTONS:
        cmd.button = t
        cmd.action = "mouse"
    elif t == "mouse":
        cmd.action = "mouse"
        if len(toks) > 2:
            cmd.button = _parse_button(toks[2].lower())
    else:
        key, mods = _parse_key_combo(toks[1])
        cmd.key = key
        cmd.modifiers = mods
    return cmd


def _parse_down(toks: list[str], raw: str) -> Command:
    cmd = Command("down", raw=raw)
    if len(toks) > 2:
        raise CommandError("Use down [left|right|middle].")
    if len(toks) > 1:
        cmd.button = _parse_button(toks[1].lower())
    return cmd


def _parse_up(toks: list[str], raw: str) -> Command:
    cmd = Command("up", raw=raw)
    i = 1
    while i < len(toks):
        t = toks[i]
        if t.lower() in MOUSE_BUTTONS:
            cmd.button = t.lower()
        else:
            x, y = _parse_size_pair(t, "coordinates")
            cmd.x, cmd.y = x, y
        i += 1
    return cmd


def _parse_text(toks: list[str], raw: str, name: str = "text") -> Command:
    # text is the raw remainder after the command word (quotes are stripped if
    # the whole argument is quoted).
    rest = raw[len(toks[0]) :].lstrip()
    if len(rest) >= 2 and rest[0] == rest[-1] and rest[0] in "\"'":
        rest = rest[1:-1]
    if not rest:
        raise CommandError(f"Use {name} TEXT.")
    return Command(name, raw=raw, text=rest)


_SLEEP_GLUED = re.compile(r"^sleep(\d+(?:\.\d+)?)$", re.IGNORECASE)


def _parse_sleep(toks: list[str], raw: str) -> Command:
    # "Use sleep or sleepMILLISECONDS": bare `sleep` is zero duration and
    # `sleep<ms>` (or `sleep <ms>`) carries a millisecond duration.
    if len(toks) == 1:
        m = _SLEEP_GLUED.match(toks[0])
        if m:
            v = parse_number(m.group(1))
            if v < 0:
                raise CommandError(
                    "Duration must be a finite, non-negative number of milliseconds."
                )
            return Command("sleep", raw=raw, duration_ms=v)
        return Command("sleep", raw=raw, duration_ms=0.0)
    if len(toks) == 2:
        try:
            v = parse_number(toks[1])
        except ValueError as exc:
            raise CommandError(
                "Duration must be a finite, non-negative number of milliseconds."
            ) from exc
        if v < 0 or v != v:
            raise CommandError(
                "Duration must be a finite, non-negative number of milliseconds."
            )
        return Command("sleep", raw=raw, duration_ms=v)
    raise CommandError("Use sleep or sleepMILLISECONDS.")
    try:
        v = parse_number(toks[1])
    except ValueError as exc:
        raise CommandError(
            "Duration must be a finite, non-negative number of milliseconds."
        ) from exc
    if v < 0 or v != v:
        raise CommandError(
            "Duration must be a finite, non-negative number of milliseconds."
        )
    return Command("sleep", raw=raw, duration_ms=v)


def _parse_sleep_ms(toks: list[str], raw: str) -> Command:
    if len(toks) != 2:
        raise CommandError("Use sleep or sleepMILLISECONDS.")
    v, _ = _parse_duration_ms(toks, 1)
    return Command("sleep", raw=raw, duration_ms=v)


def _parse_wait(toks: list[str], raw: str) -> Command:
    if len(toks) != 2:
        raise CommandError(
            "Use wait TIMESTAMP with one finite, nonnegative monotonic reference timestamp in seconds."
        )
    try:
        v = parse_number(toks[1])
    except ValueError as exc:
        raise CommandError(
            "Use wait TIMESTAMP with one finite, nonnegative monotonic reference timestamp in seconds."
        ) from exc
    if v < 0:
        raise CommandError(
            "Use wait TIMESTAMP with one finite, nonnegative monotonic reference timestamp in seconds."
        )
    if v > MAX_WAIT_SECONDS:
        raise CommandError("The wait timestamp is too large.")
    return Command("wait", raw=raw, timestamp=v)


def _parse_confirm(toks: list[str], raw: str) -> Command:
    if len(toks) == 2 and toks[1].lower() == "cancel":
        return Command("confirm", raw=raw, cancel=True)
    if len(toks) != 3:
        raise CommandError("Use confirm MILLISECONDS X,Y with a positive duration.")
    try:
        ms = parse_number(toks[1])
    except ValueError as exc:
        raise CommandError(
            "Use confirm MILLISECONDS X,Y with a positive duration."
        ) from exc
    if not (ms > 0):
        raise CommandError("Use confirm MILLISECONDS X,Y with a positive duration.")
    try:
        x, y = _parse_size_pair(toks[2], "absolute picture coordinates")
    except CommandError as exc:
        raise CommandError(
            "Use confirm MILLISECONDS X,Y with absolute picture coordinates."
        ) from exc
    return Command("confirm", raw=raw, duration_ms=ms, x=x, y=y)


def _parse_screenshot(toks: list[str], raw: str) -> Command:
    name = SCREENSHOT_COMMANDS[toks[0].lower()]
    if name in ("screenshotRegion", "screenshotRegionToClipboard"):
        if len(toks) != 2:
            raise CommandError(f"Use {name} X1,Y1,X2,Y2.")
        parts = toks[1].split(",")
        if len(parts) != 4:
            raise CommandError(f"Use {name} X1,Y1,X2,Y2.")
        try:
            x1, y1, x2, y2 = (parse_number(p) for p in parts)
        except ValueError as exc:
            raise CommandError(f"Use {name} X1,Y1,X2,Y2.") from exc
        if any(n != int(n) for n in (x1, y1, x2, y2)):
            raise CommandError(f"{name} requires integer picture coordinates.")
        return Command(name, raw=raw, points=[(x1, y1), (x2, y2)])
    if len(toks) != 1:
        raise CommandError(f"{name} takes no arguments.")
    return Command(name, raw=raw)


def _parse_release(toks: list[str], raw: str) -> Command:
    if len(toks) != 1:
        raise CommandError("release takes no arguments and clears all holds.")
    return Command("release", raw=raw)


# Drawing commands


def _drawing_common(cmd: Command, tail: list[str], i: int) -> int:
    """Parse trailing option tokens shared by drawing commands."""
    while i < len(tail):
        t = tail[i]
        if t == "tint":
            if i + 1 >= len(tail):
                raise CommandError("Missing tint color.")
            try:
                cmd.tint = parse_color(tail[i + 1])
            except ValueError as exc:
                raise CommandError(f"Invalid color {tail[i + 1]!r}.") from exc
            i += 2
        elif t == "radius":
            if i + 1 >= len(tail):
                raise CommandError("radius is nonnegative.")
            try:
                cmd.radius = parse_number(tail[i + 1])
            except ValueError as exc:
                raise CommandError("radius is nonnegative.") from exc
            if cmd.radius < 0:
                raise CommandError("radius is nonnegative.")
            i += 2
        elif t == "id":
            if i + 1 >= len(tail):
                raise CommandError("Missing drawing id.")
            try:
                cmd.id = parse_identifier(tail[i + 1])
            except ValueError as exc:
                raise CommandError(f"Invalid drawing id {tail[i + 1]!r}.") from exc
            i += 2
        elif t in ("color", "fill", "stroke"):
            if i + 1 >= len(tail):
                raise CommandError(f"Missing {t} color.")
            try:
                color = parse_color(tail[i + 1])
            except ValueError as exc:
                raise CommandError(f"Invalid color {tail[i + 1]!r}.") from exc
            setattr(cmd, t, color)
            i += 2
        elif t == "width":
            if i + 1 >= len(tail):
                raise CommandError("Width and size must be positive finite numbers.")
            try:
                w = parse_number(tail[i + 1])
            except ValueError as exc:
                raise CommandError(
                    "Width and size must be positive finite numbers."
                ) from exc
            if not (w > 0):
                raise CommandError("Width and size must be positive finite numbers.")
            cmd.width = w
            i += 2
        elif t == "style":
            if i + 1 >= len(tail):
                raise CommandError("Missing text style.")
            style = tail[i + 1].lower()
            if style not in TEXT_STYLES:
                raise CommandError("STYLE is " + ", ".join(TEXT_STYLES) + ".")
            cmd.style = style
            i += 2
        elif t == "size":
            if i + 1 >= len(tail):
                raise CommandError("Width and size must be positive finite numbers.")
            try:
                s = parse_number(tail[i + 1])
            except ValueError as exc:
                raise CommandError(
                    "Width and size must be positive finite numbers."
                ) from exc
            if not (s > 0):
                raise CommandError("Width and size must be positive finite numbers.")
            cmd.width = s
            i += 2
        elif t == "font":
            if i + 1 >= len(tail):
                raise CommandError("Missing font name.")
            cmd.font = tail[i + 1]
            i += 2
        elif t == "emphasized":
            cmd.emphasized = True
            i += 1
        else:
            raise CommandError(f"Unknown drawing option {t!r}.")
    return i


def _parse_drawing(toks: list[str], raw: str) -> Command:
    name = toks[0].lower()
    cmd = Command(name, raw=raw)
    if name == "platter":
        if len(toks) < 2:
            raise CommandError(
                "platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative."
            )
        coords = toks[1].split(",")
        if len(coords) != 4:
            raise CommandError(
                "platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative."
            )
        try:
            x1, y1, x2, y2 = (parse_number(c) for c in coords)
        except ValueError as exc:
            raise CommandError(
                "platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative."
            ) from exc
        if x2 <= x1 or y2 <= y1:
            raise CommandError(
                "platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]; nonempty corners, radius is nonnegative."
            )
        cmd.points = [(x1, y1), (x2, y2)]
        _drawing_common(cmd, toks[1:], 1)
        return cmd
    if name == "label":
        # Whole-line form: label X,Y [COLOR] [style STYLE | size N] [font "NAME"]
        # [emphasized] [id NAME] : TEXT
        if ":" not in raw:
            raise CommandError(
                'label X,Y [COLOR] [style STYLE | size N] [font "NAME"] [emphasized] [id NAME] : TEXT. STYLE is '
                + ", ".join(TEXT_STYLES)
                + "."
            )
        head, _, text = raw.partition(":")
        # The first colon separates the label head from its text.
        text = text.lstrip()
        cmd.label_text = text
        head_toks = _tokens(head)
        if len(head_toks) < 2 or head_toks[0].lower() != "label":
            raise CommandError(
                'label X,Y [COLOR] [style STYLE | size N] [font "NAME"] [emphasized] [id NAME] : TEXT. STYLE is '
                + ", ".join(TEXT_STYLES)
                + "."
            )
        try:
            x, y = _parse_size_pair(head_toks[1], "label coordinates")
        except CommandError as exc:
            raise CommandError(
                "label X,Y ... : TEXT requires a coordinate pair."
            ) from exc
        cmd.x, cmd.y = x, y
        tail = head_toks[2:]
        i = 0
        while i < len(tail):
            t = tail[i]
            # an unadorned COLOR token
            if t not in ("style", "size", "font", "emphasized", "id"):
                if cmd.color is None:
                    try:
                        cmd.color = parse_color(t)
                    except ValueError as exc:
                        raise CommandError(f"Invalid color {t!r}.") from exc
                    i += 1
                    continue
                raise CommandError(f"Unknown label option {t!r}.")
            i = _drawing_common(cmd, tail, i)
        return cmd
    if name == "polyline":
        if len(toks) < 3:
            raise CommandError(
                "polyline X1,Y1 X2,Y2 ... [COLOR] [stroke COLOR] [width N] [id NAME]; at least two different points."
            )
        i = 1
        while i < len(toks) and "," in toks[i]:
            cmd.points.append(_parse_size_pair(toks[i], "polyline points"))
            i += 1
        if len(set(cmd.points)) < 2:
            raise CommandError(
                "polyline X1,Y1 X2,Y2 ... [COLOR] [stroke COLOR] [width N] [id NAME]; at least two different points."
            )
        tail = toks[i:]
        if tail and tail[0] not in ("color", "stroke", "width", "id"):
            try:
                cmd.color = parse_color(tail[0])
                tail = tail[1:]
            except ValueError:
                pass
        i = _drawing_common(cmd, tail, 0)
        if i != len(tail):
            raise CommandError("Unknown drawing command.")
        return cmd
    if name == "arc":
        if len(toks) < 2:
            raise CommandError(
                "arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME]."
            )
        parts = toks[1].split(",")
        if len(parts) != 5:
            raise CommandError(
                "arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME]."
            )
        try:
            cx, cy, r, a0, a1 = (parse_number(p) for p in parts)
        except ValueError as exc:
            raise CommandError(
                "arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME]."
            ) from exc
        if r <= 0:
            raise CommandError(
                "Coordinates and circle radius must be inside the picture."
            )
        cmd.cx, cmd.cy, cmd.radius = cx, cy, r
        cmd.start_angle, cmd.end_angle = a0, a1
        tail = toks[2:]
        if tail and tail[0] not in ("color", "stroke", "width", "id"):
            try:
                cmd.color = parse_color(tail[0])
                tail = tail[1:]
            except ValueError:
                pass
        _drawing_common(cmd, tail, 0)
        return cmd
    if name == "circle":
        if len(toks) < 2:
            raise CommandError(
                "circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]."
            )
        parts = toks[1].split(",")
        if len(parts) != 3:
            raise CommandError(
                "circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]."
            )
        try:
            cx, cy, r = (parse_number(p) for p in parts)
        except ValueError as exc:
            raise CommandError(
                "circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]."
            ) from exc
        if r <= 0:
            raise CommandError(
                "Coordinates and circle radius must be inside the picture."
            )
        cmd.cx, cmd.cy, cmd.radius = cx, cy, r
        tail = toks[2:]
        if tail and tail[0] not in ("color", "fill", "stroke", "width", "id"):
            try:
                cmd.color = parse_color(tail[0])
                tail = tail[1:]
            except ValueError:
                pass
        _drawing_common(cmd, tail, 0)
        return cmd
    if name in ("line", "rect"):
        if len(toks) < 2:
            raise CommandError(
                f"{name} X1,Y1,X2,Y2 [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]; "
                + (
                    "different endpoints inside the picture."
                    if name == "line"
                    else "nonempty top-left to bottom-right inside the picture."
                )
            )
        parts = toks[1].split(",")
        if len(parts) != 4:
            raise CommandError(
                f"{name} X1,Y1,X2,Y2 [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]; "
                + (
                    "different endpoints inside the picture."
                    if name == "line"
                    else "nonempty top-left to bottom-right inside the picture."
                )
            )
        try:
            x1, y1, x2, y2 = (parse_number(p) for p in parts)
        except ValueError as exc:
            raise CommandError(f"Invalid {name} coordinates.") from exc
        if name == "line" and (x1 == x2 and y1 == y2):
            raise CommandError(
                "line X1,Y1,X2,Y2 [COLOR] [stroke COLOR] [width N] [id NAME]; different endpoints inside the picture."
            )
        if name == "rect" and (x2 <= x1 or y2 <= y1):
            raise CommandError(
                "rect X1,Y1,X2,Y2 [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]; nonempty top-left to bottom-right inside the picture."
            )
        cmd.points = [(x1, y1), (x2, y2)]
        tail = toks[2:]
        if tail and tail[0] not in ("color", "fill", "stroke", "width", "id"):
            try:
                cmd.color = parse_color(tail[0])
                tail = tail[1:]
            except ValueError:
                pass
        _drawing_common(cmd, tail, 0)
        return cmd
    raise CommandError("Unknown drawing command.")


# Ink commands

_INK_RE = re.compile(r"^(pen[2-7]|eraser|selection|text1|bg)\b")
_AT_SIZE = re.compile(r"^@(\d+)$")


def _parse_ink(toks: list[str], raw: str) -> Command:
    tool = toks[0].lower()
    cmd = Command("ink", raw=raw, tool=tool)
    rest = toks[1:]
    if not rest:
        raise CommandError("Unknown ink tool.")
    i = 0
    if tool == "text1":
        # text1 [COLOR] [SIZE] X,Y:TEXT
        if len(rest) < 1:
            raise CommandError(
                "Use text1 [COLOR] [SIZE] X,Y:TEXT. Only text1 accepts text."
            )
        text_tok = " ".join(rest)
        if ":" not in text_tok:
            raise CommandError("Start a label with X,Y:TEXT.")
        coord_part, _, label = text_tok.partition(":")
        ctoks = coord_part.split()
        if len(ctoks) == 0:
            raise CommandError("Start a label with X,Y:TEXT.")
        try:
            x, y = _parse_size_pair(ctoks[-1], "ink coordinates")
        except CommandError as exc:
            raise CommandError("Start a label with X,Y:TEXT.") from exc
        cmd.ink_points = [(x, y)]
        cmd.ink_text = label
        for t in ctoks[:-1]:
            if t.startswith("@"):
                m = _AT_SIZE.match(t)
                if not m:
                    raise CommandError("Use @1 to @10000 on pens, bg or erase.")
                cmd.ink_size = float(m.group(1))
            else:
                try:
                    cmd.ink_color = parse_color(t)
                except ValueError:
                    if cmd.ink_size is None:
                        try:
                            cmd.ink_size = parse_number(t)
                        except ValueError as exc:
                            raise CommandError(f"Unexpected ink token {t!r}.") from exc
                    else:
                        raise CommandError(f"Unexpected ink token {t!r}.")
        return cmd
    # Remaining ink tools share a flat token stream.
    while i < len(rest):
        t = rest[i]
        low = t.lower()
        if low in ("move", "down", "up", "copy", "cut", "paste", "on", "off"):
            cmd.action = low
            i += 1
            continue
        if size := _AT_SIZE.match(t):
            n = int(size.group(1))
            if not (1 <= n <= 10000):
                raise CommandError("Use @1 to @10000 on pens, bg or erase.")
            cmd.ink_size = float(n)
            i += 1
            continue
        if "," in t:
            x, y = _parse_size_pair(t, "ink coordinates")
            cmd.ink_points.append((x, y))
            i += 1
            continue
        try:
            cmd.ink_color = parse_color(t)
            i += 1
            continue
        except ValueError:
            pass
        if low in ("left", "right", "single", "double", "select"):
            cmd.action = low
            i += 1
            continue
        raise CommandError(f"Unknown ink command {t!r}.")
    if tool == "bg":
        if cmd.action not in ("on", "off", "move", "down", "up"):
            raise CommandError(
                "Use bg on [COLOR] or bg off for text backgrounds. Marker actions are move, down and up."
            )
        if cmd.action == "move" and not cmd.ink_points:
            raise CommandError(
                "Use bg move [@SPEED] X,Y. Set color and width with bg down."
            )
        return cmd
    if tool == "selection":
        if cmd.action not in ("copy", "cut", "paste", "", "down", "up", "move"):
            raise CommandError(
                "Use selection copy, selection cut or selection paste [X,Y]."
            )
        if not cmd.action and not cmd.ink_points:
            raise CommandError("Unknown ink tool.")
        return cmd
    if tool == "eraser":
        if cmd.action == "move" and not cmd.ink_points:
            raise CommandError("Start with an absolute point.")
        return cmd
    # pens
    if not cmd.action and not cmd.ink_points:
        raise CommandError("Unknown ink tool.")
    if cmd.action == "move" and not cmd.ink_points:
        raise CommandError("Start with an absolute point.")
    return cmd


# Top-level parse and validation


def parse_command(line: str) -> Command:
    """Parse one command line (without validation against a picture)."""
    try:
        return _parse_line(line)
    except CommandError:
        raise
    except (ValueError, OverflowError) as exc:
        raise CommandError("Invalid command argument.") from exc


def _parse_line(line: str) -> Command:
    stripped = line.strip()
    if not stripped:
        raise CommandError("Expected a Scubadive app command.")
    if _INK_RE.match(stripped):
        toks = _tokens(stripped)
        return _parse_ink(toks, stripped)
    toks = _tokens(stripped)
    word = toks[0]
    low = word.lower()
    if low in ("hangup", "stop", "inspect", "canvaslist", "canvas.list", "clearannotations", "annotations.clear") and len(toks) != 1:
        raise CommandError(f"{low} takes no arguments.")
    if low == "move":
        return _parse_move(toks, stripped)
    if low == "click":
        return _parse_click(toks, stripped)
    if low == "drag":
        return _parse_drag(toks, stripped)
    if low == "scroll":
        return _parse_scroll(toks, stripped)
    if low == "press":
        return _parse_press(toks, stripped)
    if low == "hold":
        return _parse_hold(toks, stripped)
    if low == "down":
        return _parse_down(toks, stripped)
    if low == "up":
        return _parse_up(toks, stripped)
    if low == "text":
        cmd = _parse_text(toks, stripped)
        if not cmd.text:
            raise CommandError("Use text TEXT.")
        return cmd
    if low == "type":
        cmd = _parse_text(toks, stripped, "type")
        cmd.name = "text"
        return cmd
    if low == "sleep" or _SLEEP_GLUED.match(word):
        return _parse_sleep(toks, stripped)
    if low == "sleepmilliseconds":
        return _parse_sleep_ms(toks, stripped)
    if low == "wait":
        return _parse_wait(toks, stripped)
    if low == "confirm":
        return _parse_confirm(toks, stripped)
    if low == "release":
        return _parse_release(toks, stripped)
    if low in SCREENSHOT_COMMANDS:
        return _parse_screenshot(toks, stripped)
    if low in ("clearannotations", "annotations.clear"):
        return Command("clearAnnotations", raw=stripped)
    if low in ("canvaslist", "canvas.list"):
        return Command("canvasList", raw=stripped)
    if low == "hangup" or low == "stop":
        return Command("hangup", raw=stripped)
    if low == "inspect":
        return Command("inspect", raw=stripped)
    if low == "task":
        if len(toks) < 3 or toks[1].lower() not in ("activate", "dismiss", "finish"):
            raise CommandError("Use task activate|dismiss|finish TASK_ID.")
        cmd = Command("task", raw=stripped, action=toks[1].lower())
        cmd.task_id = toks[2]
        if len(toks) >= 4:
            cmd.reason = " ".join(toks[3:])
        return cmd
    if low == "symbolic":
        if len(toks) != 2 or toks[1].lower() not in SYMBOLIC_HOTKEYS:
            raise CommandError("Unknown symbolic hotkey.")
        return Command("hotkey", raw=stripped, key=toks[1].lower())
    if low in ("hotkey", "key"):
        if len(toks) < 2:
            raise CommandError("Missing hotkey.")
        if len(toks) > 3:
            raise CommandError("Unexpected hotkey argument.")
        if toks[1].lower() in SYMBOLIC_HOTKEYS and len(toks) == 2:
            return Command("hotkey", raw=stripped, key=toks[1].lower())
        key, mods = _parse_key_combo(toks[1])
        cmd = Command("press", raw=stripped, key=key, modifiers=mods)
        if len(toks) > 2:
            cmd.duration_ms, _ = _parse_duration_ms(toks, 2)
        return cmd
    if low in DRAWING_NAMES:
        return _parse_drawing(toks, stripped)
    raise CommandError("Expected a Scubadive app command.")


def validate_command(cmd: Command, picture: Optional[Picture]) -> None:
    """Validate coordinate ranges and per-command constraints against a picture."""
    if picture is None:
        return
    w, h = picture.width, picture.height

    def inside(x: float, y: float) -> bool:
        return 0 <= x <= w and 0 <= y <= h

    if cmd.name.startswith("screenshotRegion"):
        (x, y), (right, bottom) = cmd.points
        if not (0 <= x < right <= w and 0 <= y < bottom <= h):
            raise CommandError("Screenshot region must be inside the picture and have positive area.")
    elif cmd.name in ("move", "click", "up") and cmd.x is not None:
        if cmd.relative:
            # the target is only known at execution time
            pass
        elif not inside(cmd.x or 0.0, cmd.y or 0.0):
            raise CommandError(
                "Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets."
            )
    elif cmd.name == "drag":
        for x, y in cmd.points:
            if not inside(x, y):
                raise CommandError(
                    "Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets."
                )
    elif cmd.name == "confirm":
        if not inside(cmd.x or 0.0, cmd.y or 0.0):
            raise CommandError(
                "Use confirm MILLISECONDS X,Y with absolute picture coordinates."
            )
    elif cmd.name in ("platter", "rect", "line"):
        for x, y in cmd.points:
            if not inside(x, y):
                raise CommandError(
                    "Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA."
                )
    elif cmd.name == "polyline":
        for x, y in cmd.points:
            if not inside(x, y):
                raise CommandError(
                    "Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA."
                )
    elif cmd.name in ("circle", "arc"):
        cx, cy, r = cmd.cx or 0.0, cmd.cy or 0.0, cmd.radius or 0.0
        if cx - r < 0 or cy - r < 0 or cx + r > w or cy + r > h:
            raise CommandError(
                "Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA."
            )
    elif cmd.name == "label":
        if not inside(cmd.x or 0.0, cmd.y or 0.0):
            raise CommandError(
                "Coordinates and circle radius must be inside the picture. Width and size must be positive finite numbers. COLOR is a color name, #RRGGBB, or #RRGGBBAA."
            )
    elif cmd.name == "ink":
        for x, y in cmd.ink_points:
            if not inside(x, y):
                raise CommandError(
                    "Coordinates and circle radius must be inside the picture."
                )


def parse_commands(
    text: str,
    picture: Optional[Picture] = None,
    max_bytes: Optional[int] = None,
    stop_on_error: bool = False,
) -> list[Command]:
    """Parse strictly. Use parse_reply for a diagnostic prefix and first error."""
    if max_bytes is not None and len(text.encode("utf-8")) > max_bytes:
        raise CommandError(f"input exceeds {max_bytes}-byte limit")
    out: list[Command] = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("# "):
            continue
        if s.startswith("```"):
            continue
        cmd = parse_command(s)
        validate_command(cmd, picture)
        out.append(cmd)
    return out


def parse_reply(
    text: str,
    picture: Optional[Picture] = None,
    max_bytes: int = 8192,
) -> tuple[list[Command], Optional[str]]:
    """Resilient reply parser.

    Returns (commands, first_error). On error, parsing stops at the first bad
    line ("The rest of the affected reply was skipped"), returning the valid
    prefix and the error message. Replies larger than `max_bytes` are rejected.
    """
    if max_bytes is not None and len(text.encode("utf-8")) > max_bytes:
        return [], f"input exceeds {max_bytes}-byte limit"
    out: list[Command] = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("# ") or s.startswith("```"):
            continue
        try:
            cmd = parse_command(s)
            validate_command(cmd, picture)
        except CommandError as exc:
            return out, str(exc)
        out.append(cmd)
    return out, None


def format_command(cmd: Command) -> str:
    """Render a command back to its canonical line form."""
    if cmd.raw:
        return cmd.raw
    return cmd.name
