"""Linux / Omarchy desktop backend.

Prefers ydotool (Wayland/Hyprland-compatible, works on Omarchy) when available,
falling back to xdotool for X11 sessions. Screenshots use grim (Wayland) or
import/scrot (X11). When no tools are installed, actions are recorded without
error (headless/CI mode).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from typing import Any

from .base import DisplayInfo, PlatformCapabilities, PointerState, Screenshot
from ..geometry import Picture

KEY_CODES_YDOTOOL = {
    "a": 30,
    "s": 31,
    "d": 32,
    "f": 33,
    "h": 35,
    "g": 34,
    "j": 36,
    "k": 37,
    "l": 38,
    "z": 44,
    "x": 45,
    "c": 46,
    "v": 47,
    "b": 48,
    "n": 49,
    "m": 50,
    "q": 16,
    "w": 17,
    "e": 18,
    "r": 19,
    "y": 21,
    "t": 20,
    "u": 22,
    "i": 23,
    "o": 24,
    "p": 25,
    "1": 2,
    "2": 3,
    "3": 4,
    "4": 5,
    "5": 6,
    "6": 7,
    "7": 8,
    "8": 9,
    "9": 10,
    "0": 11,
    "minus": 12,
    "equal": 13,
    "backspace": 14,
    "tab": 15,
    "left_bracket": 26,
    "right_bracket": 27,
    "enter": 28,
    "return": 28,
    "ctrl": 29,
    "control": 29,
    "semicolon": 39,
    "apostrophe": 40,
    "grave": 41,
    "shift": 42,
    "backslash": 43,
    "comma": 51,
    "period": 52,
    "dot": 52,
    "slash": 53,
    "option": 56,
    "alt": 56,
    "left_alt": 56,
    "right_alt": 100,
    "altgr": 100,
    "right_ctrl": 97,
    "capslock": 58,
    "command": 125,
    "cmd": 125,
    "super": 125,
    "meta": 125,
    "win": 125,
    "windows": 125,
    "space": 57,
    "escape": 1,
    "esc": 1,
    "up": 103,
    "down": 108,
    "left": 105,
    "right": 106,
    "home": 102,
    "end": 107,
    "insert": 110,
    "pageup": 104,
    "page_up": 104,
    "pagedown": 109,
    "page_down": 109,
    "delete": 111,
    "left_option": 56,
    "left_shift": 42,
    "right_shift": 54,
    "f1": 59,
    "f2": 60,
    "f3": 61,
    "f4": 62,
    "f5": 63,
    "f6": 64,
    "f7": 65,
    "f8": 66,
    "f9": 67,
    "f10": 68,
    "f11": 87,
    "f12": 88,
}
MODIFIER_CODES = {"shift": 42, "ctrl": 29, "control": 29, "option": 56, "command": 125}


KEY_NAMES_XDOTOOL = {
    "enter": "Return", "return": "Return", "tab": "Tab", "backspace": "BackSpace",
    "escape": "Escape", "esc": "Escape", "delete": "Delete", "insert": "Insert",
    "home": "Home", "end": "End", "pageup": "Page_Up", "page_up": "Page_Up",
    "pagedown": "Page_Down", "page_down": "Page_Down",
    "up": "Up", "down": "Down", "left": "Left", "right": "Right",
    "left_alt": "Alt_L", "left_option": "Alt_L", "option": "alt",
    "right_alt": "Alt_R", "altgr": "Alt_R", "control": "ctrl",
    "right_ctrl": "Control_R", "left_shift": "Shift_L", "right_shift": "Shift_R",
    "command": "super", "cmd": "super", "win": "super", "windows": "super",
    "meta": "super", "capslock": "Caps_Lock", "dot": "period",
    "left_bracket": "bracketleft", "right_bracket": "bracketright",
    **{f"f{i}": f"F{i}" for i in range(1, 13)},
}


def _keysym(key: str) -> str:
    low = key.lower()
    return KEY_NAMES_XDOTOOL.get(low, low)


def _run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        capture_output=True,
        check=False,
        timeout=kwargs.pop("timeout", 10),
        **kwargs,
    )


class LinuxPlatform:
    name = "linux"

    def __init__(self, *, dry_run: bool = False, **_: Any):
        self.dry_run = dry_run
        self._has_ydotool = shutil.which("ydotool") is not None
        self._has_xdotool = shutil.which("xdotool") is not None
        self._has_grim = shutil.which("grim") is not None
        self._has_x11 = bool(os.environ.get("DISPLAY"))
        self.capabilities = PlatformCapabilities(
            name="linux",
            symbolic_hotkeys=False,
            confirm=True,
            local_mac=False,
            ink=True,
            drawings=True,
            screenshots=self._has_grim
            or shutil.which("import") is not None
            or shutil.which("scrot") is not None,
            key_names=tuple(KEY_CODES_YDOTOOL),
            can_key_text=True,
        )
        self._events: list[tuple] = []
        self._x = 0.0
        self._y = 0.0

    # Displays
    def _wayland_outputs(self) -> list[DisplayInfo]:
        if self._has_grim:
            try:
                out = _run(["hyprctl", "monitors", "-j"])
                if out.returncode == 0:
                    monitors = json.loads(out.stdout)
                    result = []
                    for i, m in enumerate(monitors):
                        result.append(
                            DisplayInfo(
                                id=str(m.get("name", i)),
                                x=float(m.get("x", 0)),
                                y=float(m.get("y", 0)),
                                width=float(m.get("width", 1920)),
                                height=float(m.get("height", 1080)),
                                primary=i == 0,
                                name=str(m.get("name", "")),
                            )
                        )
                    if result:
                        return result
            except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
                pass
        return [DisplayInfo(id="main", x=0, y=0, width=1920, height=1080, primary=True)]

    def _xrandr_outputs(self) -> list[DisplayInfo]:
        try:
            out = _run(["xrandr", "--query"])
            if out.returncode != 0:
                raise OSError
            displays: list[DisplayInfo] = []
            import re

            for line in out.stdout.decode("utf-8", "replace").splitlines():
                m = re.match(
                    r"(\S+) connected(?: primary)? (\d+)x(\d+)\+(\d+)\+(\d+)", line
                )
                if m:
                    name, w, h, x, y = m.groups()
                    displays.append(
                        DisplayInfo(
                            id=name,
                            x=float(x),
                            y=float(y),
                            width=float(w),
                            height=float(h),
                            primary=" primary " in line
                            or bool(displays is not None and not displays),
                        )
                    )
            if displays:
                displays[0].primary = True
                return displays
        except (OSError, subprocess.SubprocessError):
            pass
        return [DisplayInfo(id="main", x=0, y=0, width=1920, height=1080, primary=True)]

    def displays(self) -> list[DisplayInfo]:
        wayland = (
            os.environ.get("WAYLAND_DISPLAY")
            or os.environ.get("XDG_SESSION_TYPE") == "wayland"
        )
        if wayland and shutil.which("hyprctl"):
            return self._wayland_outputs()
        if self._has_x11:
            return self._xrandr_outputs()
        return [DisplayInfo(id="main", x=0, y=0, width=1920, height=1080, primary=True)]

    def picture(self, display_id: str = "") -> Picture:
        ds = self.displays()
        d = next((d for d in ds if d.id == display_id), None) or next(
            (d for d in ds if d.primary), ds[0]
        )
        return d.picture()

    def screenshot(self, display_id: str = "") -> Screenshot:
        pic = self.picture(display_id)
        png = b""
        if not self.dry_run:
            if self._has_grim:
                args = ["grim", "-"]
                if display_id and display_id not in ("main", "0"):
                    args.insert(1, "-o")
                    args.insert(2, display_id)
                out = _run(args, timeout=15)
                if out.returncode == 0:
                    png = out.stdout
            elif shutil.which("import"):
                out = _run(["import", "-window", "root", "png:-"], timeout=15)
                if out.returncode == 0:
                    png = out.stdout
            elif shutil.which("scrot"):
                tmp = "/tmp/scubadive-shot.png"
                out = _run(["scrot", tmp], timeout=15)
                if out.returncode == 0:
                    try:
                        png = open(tmp, "rb").read()
                    finally:
                        try:
                            os.unlink(tmp)
                        except OSError:
                            pass
        return Screenshot(
            picture=pic,
            png=png,
            display_id=display_id or "main",
            source="grim" if self._has_grim else "x11",
        )

    # Input helpers
    def _ydo(self, *args: str) -> None:
        if self.dry_run or not self._has_ydotool:
            return
        _run(["ydotool", *args])

    def _xdo(self, *args: str) -> None:
        if self.dry_run or not self._has_xdotool:
            return
        _run(["xdotool", *args])

    # Pointer
    def pointer(self) -> PointerState:
        if self._has_xdotool and not self.dry_run:
            out = _run(["xdotool", "getmouselocation", "--shell"])
            if out.returncode == 0:
                vals = dict(
                    line.split("=", 1)
                    for line in out.stdout.decode().splitlines()
                    if "=" in line
                )
                try:
                    return PointerState(
                        float(vals.get("X", 0)),
                        float(vals.get("Y", 0)),
                        vals.get("SCREEN", "0"),
                    )
                except ValueError:
                    pass
        return PointerState(self._x, self._y, "main")

    def move_to(self, x: float, y: float, duration_ms: float = 0.0) -> None:
        self._events.append(("move", x, y, duration_ms))
        self._x, self._y = x, y
        if self._has_ydotool:
            self._ydo("mousemove", "--absolute", "-x", str(int(x)), "-y", str(int(y)))
        else:
            self._xdo("mousemove", "--sync", str(int(x)), str(int(y)))

    def click(self, button: str = "left", count: int = 1) -> None:
        self._events.append(("click", button, count))
        code = {"left": "0xC0", "right": "0xC1", "middle": "0xC2"}[button]
        for _ in range(count):
            if self._has_ydotool:
                self._ydo("click", code)
            else:
                self._xdo(
                    "click",
                    "--repeat",
                    "1",
                    {"left": "1", "right": "3", "middle": "2"}[button],
                )

    def mouse_down(self, button: str = "left") -> None:
        self._events.append(("mouse_down", button))
        code = {"left": "0x40", "right": "0x41", "middle": "0x42"}[button]
        if self._has_ydotool:
            self._ydo("click", code)
        else:
            self._xdo("mousedown", {"left": "1", "right": "3", "middle": "2"}[button])

    def mouse_up(self, button: str = "left") -> None:
        self._events.append(("mouse_up", button))
        code = {"left": "0x80", "right": "0x81", "middle": "0x82"}[button]
        if self._has_ydotool:
            self._ydo("click", code)
        else:
            self._xdo("mouseup", {"left": "1", "right": "3", "middle": "2"}[button])

    def scroll(self, dy: int, dx: int = 0) -> None:
        self._events.append(("scroll", dy, dx))
        if self._has_ydotool:
            self._ydo("mousemove", "--wheel", "-x", str(dx), "-y", str(dy))
        else:
            if dy:
                self._xdo(
                    "click", "--repeat", str(abs(dy) // 60 + 1), "4" if dy > 0 else "5"
                )

    # Keyboard

    def _code(self, key: str) -> int:
        low = key.lower()
        if low in KEY_CODES_YDOTOOL:
            return KEY_CODES_YDOTOOL[low]
        if len(low) == 1 and low.isalpha():
            return KEY_CODES_YDOTOOL[low]
        raise ValueError(
            f"key {key!r} is unavailable in the current keyboard layout. Use text for literal text."
        )

    def key_down(self, key: str, modifiers: list[str] | None = None) -> None:
        self._events.append(("key_down", key, tuple(modifiers or [])))
        if self._has_ydotool:
            self._ydo("key", f"{self._code(key)}:1")
        else:
            for m in modifiers or []:
                self._xdo("keydown", _keysym(m))
            self._xdo("keydown", _keysym(key))

    def key_up(self, key: str, modifiers: list[str] | None = None) -> None:
        self._events.append(("key_up", key, tuple(modifiers or [])))
        if self._has_ydotool:
            self._ydo("key", f"{self._code(key)}:0")
        else:
            self._xdo("keyup", _keysym(key))
            for m in reversed(modifiers or []):
                self._xdo("keyup", _keysym(m))

    def type_text(self, text: str) -> None:
        self._events.append(("type_text", text))
        if self._has_ydotool:
            self._ydo("type", "--", text)
        else:
            self._xdo("type", "--delay", "5", "--", text)

    def symbolic_hotkey(self, name: str) -> None:
        """Linux has no Carbon symbolic hotkeys; map the common ones."""
        self._events.append(("symbolic_hotkey", name))
        combos = {
            "spotlight": ["super", "space"],
            "show_desktop": ["super", "d"],
            "space_left": ["super", "ctrl", "left"],
            "space_right": ["super", "ctrl", "right"],
        }
        if name in combos and self._has_xdotool:
            self._xdo("key", "--clearmodifiers", "+".join(combos[name]))
        elif name in combos and self._has_ydotool:
            events = [f"{self._code(k)}:1" for k in combos[name]]
            events += [f"{self._code(k)}:0" for k in reversed(combos[name])]
            self._ydo("key", *events)

    def set_clipboard(self, text: str) -> None:
        self._events.append(("clipboard", text))
        if self.dry_run:
            return
        for tool, args in (
            ("wl-copy", []),
            ("xclip", ["-selection", "clipboard"]),
            ("xsel", ["--clipboard", "--input"]),
        ):
            if shutil.which(tool):
                try:
                    subprocess.run(
                        [tool, *args],
                        input=text.encode("utf-8"),
                        check=False,
                        timeout=5,
                    )
                except (OSError, subprocess.SubprocessError):
                    pass
                return

    def sleep_ms(self, ms: float) -> None:
        self._events.append(("sleep", ms))
        if not self.dry_run and ms > 0:
            time.sleep(ms / 1000.0)
