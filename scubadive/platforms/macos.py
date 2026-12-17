"""macOS desktop input via Quartz and point-based screencapture rectangles."""

from __future__ import annotations

import shutil
import tempfile
import time
from importlib import import_module
from pathlib import Path
from typing import Any

from .base import DisplayInfo, PlatformCapabilities, PointerState, Screenshot, capture_rect, checked_png
from .linux import _run
from ..geometry import Picture

# macOS ANSI virtual key codes (US layout) for common named keys.
KEY_CODES = {
    "a": 0,
    "s": 1,
    "d": 2,
    "f": 3,
    "h": 4,
    "g": 5,
    "z": 6,
    "x": 7,
    "c": 8,
    "v": 9,
    "b": 11,
    "q": 12,
    "w": 13,
    "e": 14,
    "r": 15,
    "y": 16,
    "t": 17,
    "1": 18,
    "2": 19,
    "3": 20,
    "4": 21,
    "6": 22,
    "5": 23,
    "equal": 24,
    "9": 25,
    "7": 26,
    "minus": 27,
    "8": 28,
    "0": 29,
    "right_bracket": 30,
    "o": 31,
    "u": 32,
    "left_bracket": 33,
    "i": 34,
    "p": 35,
    "return": 36,
    "enter": 36,
    "l": 37,
    "j": 38,
    "apostrophe": 39,
    "k": 40,
    "semicolon": 41,
    "backslash": 42,
    "comma": 43,
    "slash": 44,
    "n": 45,
    "m": 46,
    "period": 47,
    "tab": 48,
    "space": 49,
    "grave": 50,
    "backspace": 51,
    "escape": 53,
    "delete": 117,
    "home": 115,
    "end": 119,
    "pageup": 116,
    "pagedown": 121,
    "left": 123,
    "right": 124,
    "down": 125,
    "up": 126,
    "command": 55,
    "shift": 56,
    "capslock": 57,
    "option": 58,
    "ctrl": 59,
    "right_shift": 60,
    "right_option": 61,
    "right_ctrl": 62,
    "right_cmd": 54,
    "right_command": 54,
    "control": 59,
    "f1": 122,
    "f2": 120,
    "f3": 99,
    "f4": 118,
    "f5": 96,
    "f6": 97,
    "f7": 98,
    "f8": 100,
    "f9": 101,
    "f10": 109,
    "f11": 103,
    "f12": 111,
}
MODIFIER_FLAGS = {
    "shift": 1 << 17,
    "right_shift": 1 << 17,
    "ctrl": 1 << 18,
    "control": 1 << 18,
    "right_ctrl": 1 << 18,
    "option": 1 << 19,
    "right_option": 1 << 19,
    "command": 1 << 20,
    "right_cmd": 1 << 20,
    "right_command": 1 << 20,
}


def _have_quartz() -> bool:
    try:
        import_module("Quartz")
    except (ImportError, OSError):
        return False
    return True


class MacOSPlatform:
    name = "macos"

    def __init__(self, *, dry_run: bool = False, **_: Any):
        self.dry_run = dry_run
        self._events: list[tuple] = []
        self._buttons: list[str] = []
        self._modifiers: set[str] = set()
        self._x = self._y = 0.0
        self._available = not dry_run and _have_quartz()
        self.capabilities = PlatformCapabilities(
            name=self.name, symbolic_hotkeys=False, confirm=True, local_mac=True,
            screenshots=self._available and bool(shutil.which("screencapture")),
            key_names=tuple(KEY_CODES) if self._available or dry_run else (),
            can_key_text=self._available or dry_run,
        )

    def _quartz(self, *, post: bool = False):
        if not self._available:
            raise OSError("macOS requires PyObjC Quartz")
        quartz = import_module("Quartz")

        if post and not quartz.CGPreflightPostEventAccess():
            raise PermissionError("macOS denied Accessibility access for input")
        return quartz

    def displays(self) -> list[DisplayInfo]:
        if self.dry_run:
            return [DisplayInfo("main", 0, 0, 1920, 1080, True)]
        q = self._quartz()
        err, display_ids, count = q.CGGetActiveDisplayList(16, None, None)
        if err or not count:
            raise OSError("Quartz could not enumerate active displays")
        main = q.CGMainDisplayID()
        result = []
        for did in display_ids[:count]:
            bounds = q.CGDisplayBounds(did)
            result.append(DisplayInfo(str(did), bounds.origin.x, bounds.origin.y,
                                      bounds.size.width, bounds.size.height, did == main))
        return result

    def _display(self, display_id: str = "") -> DisplayInfo:
        for d in self.displays():
            if d.id == display_id or (display_id in ("", "main") and d.primary):
                return d
        raise ValueError("Unknown display")

    def picture(self, display_id: str = "") -> Picture:
        return self._display(display_id).picture()

    def screenshot(self, display_id: str = "") -> Screenshot:
        display = self._display(display_id)
        return self._capture(display, (0, 0, display.width, display.height))

    def screenshot_region(self, region) -> Screenshot:
        return self._capture(self._display(), region)

    def _capture(self, display: DisplayInfo, region) -> Screenshot:
        if self.dry_run:
            raise OSError("No screenshot available in dry run")
        q = self._quartz()
        if not q.CGPreflightScreenCaptureAccess():
            raise PermissionError("macOS denied Screen Recording access")
        x, y, w, h = capture_rect(display, region)
        mode = q.CGDisplayCopyDisplayMode(int(display.id))
        if mode is None:
            raise OSError("Quartz could not determine display scale")
        # The command takes points. Retina PNGs contain backing pixels.
        pw = round(w * q.CGDisplayModeGetPixelWidth(mode) / display.width)
        ph = round(h * q.CGDisplayModeGetPixelHeight(mode) / display.height)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "capture.png"
            _run(["screencapture", "-x", "-t", "png", f"-R{x},{y},{w},{h}", str(path)], timeout=15)
            png = checked_png(path.read_bytes(), pw, ph)
        return Screenshot(Picture(w, h), png, display.id, "screencapture")

    def pointer(self) -> PointerState:
        if self.dry_run:
            return PointerState(self._x, self._y, "main")
        q = self._quartz()
        loc = q.CGEventGetLocation(q.CGEventCreate(None))
        return PointerState(float(loc.x), float(loc.y), "main")

    def _mouse(self, button: str, action: str, point=None, count: int = 1) -> None:
        if self.dry_run:
            return
        q = self._quartz(post=True)
        side, code = {
            "left": ("Left", q.kCGMouseButtonLeft),
            "right": ("Right", q.kCGMouseButtonRight),
            "middle": ("Other", q.kCGMouseButtonCenter),
        }[button]
        kind = q.kCGEventMouseMoved if action == "Moved" else getattr(q, f"kCGEvent{side}Mouse{action}")
        if point is None:
            point = q.CGEventGetLocation(q.CGEventCreate(None))
        event = q.CGEventCreateMouseEvent(None, kind, point, code)
        if event is None:
            raise OSError("Quartz could not create a mouse event")
        if action in ("Down", "Up"):
            q.CGEventSetIntegerValueField(event, q.kCGMouseEventClickState, count)
        q.CGEventPost(q.kCGHIDEventTap, event)

    def move_to(self, x: float, y: float, duration_ms: float = 0.0) -> None:
        if self._buttons:
            self._mouse(self._buttons[-1], "Dragged", (x, y))
        else:
            self._mouse("left", "Moved", (x, y))
        self._x, self._y = x, y
        self._events.append(("move", x, y, duration_ms))

    def click(self, button: str = "left", count: int = 1) -> None:
        for i in range(1, count + 1):
            self._mouse(button, "Down", count=i)
            self._mouse(button, "Up", count=i)
        self._events.append(("click", button, count))

    def mouse_down(self, button: str = "left") -> None:
        self._mouse(button, "Down")
        self._buttons.append(button)
        self._events.append(("mouse_down", button))

    def mouse_up(self, button: str = "left") -> None:
        self._mouse(button, "Up")
        if button in self._buttons:
            self._buttons.remove(button)
        self._events.append(("mouse_up", button))

    def scroll(self, dy: int, dx: int = 0) -> None:
        if not self.dry_run:
            q = self._quartz(post=True)
            event = q.CGEventCreateScrollWheelEvent(None, q.kCGScrollEventUnitPixel, 2, int(dy), int(dx))
            if event is None:
                raise OSError("Quartz could not create a wheel event")
            q.CGEventPost(q.kCGHIDEventTap, event)
        self._events.append(("scroll", dy, dx))

    def _key(self, key: str, modifiers: list[str] | None, down: bool) -> None:
        key = key.lower()
        if key not in KEY_CODES:
            raise ValueError(f"Unsupported key {key!r}. Use text for literal text.")
        held = self._modifiers.copy()
        if key in MODIFIER_FLAGS:
            if down:
                held.add(key)
            else:
                held.discard(key)
        flags = 0
        for name in [*held, *(modifiers or [])]:
            if name.lower() not in MODIFIER_FLAGS:
                raise ValueError(f"Unsupported modifier {name!r}")
            flags |= MODIFIER_FLAGS[name.lower()]
        if not self.dry_run:
            q = self._quartz(post=True)
            event = q.CGEventCreateKeyboardEvent(None, KEY_CODES[key], down)
            if event is None:
                raise OSError("Quartz could not create a keyboard event")
            q.CGEventSetFlags(event, flags)
            q.CGEventPost(q.kCGHIDEventTap, event)
        self._modifiers = held

    def key_down(self, key: str, modifiers: list[str] | None = None) -> None:
        self._key(key, modifiers, True)
        self._events.append(("key_down", key, tuple(modifiers or [])))

    def key_up(self, key: str, modifiers: list[str] | None = None) -> None:
        self._key(key, modifiers, False)
        self._events.append(("key_up", key, tuple(modifiers or [])))

    def type_text(self, text: str) -> None:
        if not self.dry_run:
            q = self._quartz(post=True)
            for ch in text:
                units = len(ch.encode("utf-16-le")) // 2
                for down in (True, False):
                    event = q.CGEventCreateKeyboardEvent(None, 0, down)
                    if event is None:
                        raise OSError("Quartz could not create a text event")
                    q.CGEventKeyboardSetUnicodeString(event, units, ch)
                    q.CGEventPost(q.kCGHIDEventTap, event)
        self._events.append(("type_text", text))

    def symbolic_hotkey(self, name: str) -> None:
        if not self.dry_run:
            raise OSError("macOS symbolic hotkey bindings are unavailable")
        self._events.append(("symbolic_hotkey", name))

    def set_clipboard(self, text: str) -> None:
        if not self.dry_run:
            _run(["pbcopy"], input=text.encode(), timeout=5)
        self._events.append(("clipboard", text))

    def set_clipboard_image(self, shot: Screenshot) -> None:
        if self.dry_run:
            return
        shot.require_png()
        try:
            appkit = import_module("AppKit")
        except ImportError as exc:
            raise OSError("Image clipboard requires PyObjC AppKit") from exc
        board = appkit.NSPasteboard.generalPasteboard()
        board.clearContents()
        if not board.setData_forType_(shot.png, appkit.NSPasteboardTypePNG):
            raise OSError("macOS could not write the PNG to the clipboard")

    def sleep_ms(self, ms: float) -> None:
        self._events.append(("sleep", ms))
        if not self.dry_run and ms > 0:
            time.sleep(ms / 1000.0)
