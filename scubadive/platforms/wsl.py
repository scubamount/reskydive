"""Windows desktop bridge used by both native Python and WSL."""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import time
from typing import Any

from .base import DisplayInfo, PlatformCapabilities, PointerState, Screenshot, capture_rect, checked_png
from ..geometry import Picture

# Windows virtual key codes for common keys/modifiers.
VK_CODES = {
    "a": 0x41, "b": 0x42, "c": 0x43, "d": 0x44, "e": 0x45, "f": 0x46, "g": 0x47,
    "h": 0x48, "i": 0x49, "j": 0x4A, "k": 0x4B, "l": 0x4C, "m": 0x4D, "n": 0x4E,
    "o": 0x4F, "p": 0x50, "q": 0x51, "r": 0x52, "s": 0x53, "t": 0x54, "u": 0x55,
    "v": 0x56, "w": 0x57, "x": 0x58, "y": 0x59, "z": 0x5A,
    "0": 0x30, "1": 0x31, "2": 0x32, "3": 0x33, "4": 0x34, "5": 0x35, "6": 0x36,
    "7": 0x37, "8": 0x38, "9": 0x39,
    "space": 0x20, "enter": 0x0D, "return": 0x0D, "tab": 0x09, "escape": 0x1B,
    "backspace": 0x08, "delete": 0x2E, "up": 0x26, "down": 0x28, "left": 0x25,
    "right": 0x27, "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "shift": 0x10, "ctrl": 0x11, "control": 0x11, "option": 0x12, "alt": 0x12,
    "right_shift": 0xA1, "right_ctrl": 0xA3, "right_option": 0xA5, "right_command": 0x5C,
    "right_cmd": 0x5C, "insert": 0x2D, "capslock": 0x14,
    "command": 0x5B, "cmd": 0x5B, "win": 0x5B,
    "minus": 0xBD, "equal": 0xBB, "comma": 0xBC, "period": 0xBE, "slash": 0xBF,
    "semicolon": 0xBA, "apostrophe": 0xDE, "grave": 0xC0, "left_bracket": 0xDB,
    "right_bracket": 0xDD, "backslash": 0xDC,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
    "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
}
MOUSE_EVENT = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}

# INPUT contains a pointer-aligned union. Hardcoded offsets break on 32-bit hosts.
_INPUT = """
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class DesktopInput {
    [StructLayout(LayoutKind.Sequential)]
    struct Keyboard {
        public ushort key, scan;
        public uint flags, time;
        public UIntPtr extra;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct Pointer {
        public int x, y, data;
        public uint flags, time;
        public UIntPtr extra;
    }
    [StructLayout(LayoutKind.Explicit)]
    struct Payload {
        [FieldOffset(0)] public Keyboard keyboard;
        [FieldOffset(0)] public Pointer mouse;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct Input {
        public uint type;
        public Payload payload;
    }
    [DllImport("user32.dll", SetLastError=true)]
    static extern uint SendInput(uint count, Input[] events, int size);
    static readonly List<Input> pending = new List<Input>();
    const uint KEYEVENTF_UNICODE = 4, KEYEVENTF_KEYUP = 2;
    public static void Mouse(uint flags, int data) {
        Input e = new Input();
        e.payload.mouse.flags = flags;
        e.payload.mouse.data = data;
        pending.Add(e);
    }
    public static void Key(ushort key, ushort scan, uint flags) {
        Input e = new Input();
        e.type = 1;
        e.payload.keyboard.key = key;
        e.payload.keyboard.scan = scan;
        e.payload.keyboard.flags = flags;
        pending.Add(e);
    }
    public static void Text(string text) {
        foreach (char unit in text) {
            Key(0, unit, KEYEVENTF_UNICODE);
            Key(0, unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP);
        }
    }
    public static void Send() {
        Input[] events = pending.ToArray();
        if (SendInput((uint)events.Length, events, Marshal.SizeOf(typeof(Input))) != events.Length)
            throw new InvalidOperationException("SendInput rejected one or more events");
    }
}
'@
"""

_SCREEN = """
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class DesktopScreen {
    [StructLayout(LayoutKind.Sequential)] public struct Point { public int X, Y; }
    [DllImport("user32.dll")] public static extern bool GetCursorPos(out Point point);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
}
'@
if ([DesktopScreen]::SetThreadDpiAwarenessContext([IntPtr](-4)) -eq [IntPtr]::Zero) {
    throw 'Cannot select per-monitor DPI awareness'
}
Add-Type -AssemblyName System.Windows.Forms
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
"""

_READ_TEXT = """
$bytes = [Convert]::FromBase64String([Console]::In.ReadToEnd())
$text = [Text.Encoding]::Unicode.GetString($bytes)
"""


def _powershell() -> str | None:
    if os.name == "nt":
        return shutil.which("powershell") or shutil.which("pwsh")
    return shutil.which("powershell.exe") or shutil.which("pwsh.exe")


class WSLPlatform:
    name = "wsl"

    def __init__(self, *, dry_run: bool = False, **_: Any):
        self.dry_run = dry_run
        self._ps = None if dry_run else _powershell()
        self._x = self._y = 0.0
        self._events: list[tuple] = []
        self.capabilities = PlatformCapabilities(
            name=self.name, symbolic_hotkeys=False, confirm=False, local_mac=False,
            screenshots=bool(self._ps),
            key_names=tuple(VK_CODES) if dry_run or self._ps else (),
            can_key_text=dry_run or bool(self._ps),
        )

    def _run_ps(self, script: str, *, text: str | None = None, timeout: float = 15) -> bytes:
        if self.dry_run:
            return b""
        if not self._ps:
            raise OSError("Windows PowerShell is unavailable")
        body = "$ErrorActionPreference = 'Stop'\n" + script
        encoded = base64.b64encode(body.encode("utf-16-le")).decode("ascii")
        data = base64.b64encode(text.encode("utf-16-le")) if text is not None else None
        try:
            proc = subprocess.run(
                [self._ps, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                input=data, capture_output=True, timeout=timeout, check=False,
            )
        except subprocess.SubprocessError:
            raise OSError("PowerShell failed or timed out") from None
        if proc.returncode:
            raise OSError(f"PowerShell exited with status {proc.returncode}")
        return proc.stdout.strip()

    def displays(self) -> list[DisplayInfo]:
        if self.dry_run:
            return [DisplayInfo("main", 0, 0, 1920, 1080, True)]
        out = self._run_ps(_SCREEN + 'Write-Output "$($b.X) $($b.Y) $($b.Width) $($b.Height)"')
        x, y, w, h = map(int, out.split())
        if w <= 0 or h <= 0:
            raise ValueError("Invalid Windows virtual screen geometry")
        return [DisplayInfo("main", x, y, w, h, True)]

    def _display(self, display_id: str = "") -> DisplayInfo:
        if display_id not in ("", "main", "0"):
            raise ValueError("Only the Windows virtual screen is available")
        return self.displays()[0]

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
        x, y, w, h = capture_rect(display, region)
        script = _SCREEN + f"""
Add-Type -AssemblyName System.Drawing
if ($b.X -ne {display.x} -or $b.Y -ne {display.y} -or
    $b.Width -ne {display.width} -or $b.Height -ne {display.height}) {{ throw 'Display changed' }}
$bmp = [System.Drawing.Bitmap]::new({w}, {h})
$g = [System.Drawing.Graphics]::FromImage($bmp)
$ms = [System.IO.MemoryStream]::new()
try {{
    $g.CopyFromScreen({x}, {y}, 0, 0, $bmp.Size)
    $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
    [Console]::Out.Write([Convert]::ToBase64String($ms.ToArray()))
}} finally {{
    $ms.Dispose(); $g.Dispose(); $bmp.Dispose()
}}
"""
        png = base64.b64decode(self._run_ps(script, timeout=20), validate=True)
        return Screenshot(Picture(w, h), checked_png(png, w, h), display.id, "powershell")

    def pointer(self) -> PointerState:
        if self.dry_run:
            return PointerState(self._x, self._y, "main")
        out = self._run_ps(_SCREEN + """
$p = New-Object DesktopScreen+Point
if (-not [DesktopScreen]::GetCursorPos([ref]$p)) { throw 'GetCursorPos failed' }
Write-Output "$($p.X) $($p.Y) $($b.X) $($b.Y)"
""")
        x, y, left, top = map(int, out.split())
        return PointerState(x - left, y - top, "main")

    def move_to(self, x: float, y: float, duration_ms: float = 0.0) -> None:
        self._run_ps(_SCREEN + f"""
$x = $b.X + {int(x)}
$y = $b.Y + {int(y)}
if (-not [DesktopScreen]::SetCursorPos($x, $y)) {{ throw 'SetCursorPos failed' }}
$p = New-Object DesktopScreen+Point
if (-not [DesktopScreen]::GetCursorPos([ref]$p) -or $p.X -ne $x -or $p.Y -ne $y) {{
    throw 'Cursor was constrained'
}}
""")
        self._x, self._y = x, y
        self._events.append(("move", x, y, duration_ms))

    def _input(self, events: str, text: str | None = None) -> None:
        self._run_ps(_INPUT + events + "\n[DesktopInput]::Send()", text=text)

    def click(self, button: str = "left", count: int = 1) -> None:
        down, up = MOUSE_EVENT[button]
        self._input(f"for ($i=0; $i -lt {int(count)}; $i++) {{\n"
                    f"[DesktopInput]::Mouse({down}, 0); [DesktopInput]::Mouse({up}, 0) }}")
        self._events.append(("click", button, count))

    def mouse_down(self, button: str = "left") -> None:
        self._input(f"[DesktopInput]::Mouse({MOUSE_EVENT[button][0]}, 0)")
        self._events.append(("mouse_down", button))

    def mouse_up(self, button: str = "left") -> None:
        self._input(f"[DesktopInput]::Mouse({MOUSE_EVENT[button][1]}, 0)")
        self._events.append(("mouse_up", button))

    def scroll(self, dy: int, dx: int = 0) -> None:
        events = []
        if dy:
            events.append(f"[DesktopInput]::Mouse(0x0800, {int(dy)})")
        if dx:
            events.append(f"[DesktopInput]::Mouse(0x1000, {int(dx)})")
        if events:
            self._input("\n".join(events))
        self._events.append(("scroll", dy, dx))

    def _keys(self, keys: list[str], up: bool) -> None:
        events = []
        for key in keys:
            vk = VK_CODES.get(key.lower())
            if vk is None:
                raise ValueError(f"Unsupported key {key!r}. Use text for literal text.")
            extended = vk in range(0x21, 0x29) or vk in (0x2D, 0x2E, 0x5B, 0x5C, 0xA3, 0xA5)
            flags = (2 if up else 0) | int(extended)
            events.append(f"[DesktopInput]::Key({vk}, 0, {flags})")
        self._input("\n".join(events))

    def key_down(self, key: str, modifiers: list[str] | None = None) -> None:
        self._keys([*(modifiers or []), key], False)
        self._events.append(("key_down", key, tuple(modifiers or [])))

    def key_up(self, key: str, modifiers: list[str] | None = None) -> None:
        self._keys([key, *reversed(modifiers or [])], True)
        self._events.append(("key_up", key, tuple(modifiers or [])))

    def type_text(self, text: str) -> None:
        self._input(_READ_TEXT + "[DesktopInput]::Text($text)", text=text)
        self._events.append(("type_text", text))

    def symbolic_hotkey(self, name: str) -> None:
        if not self.dry_run:
            raise OSError("Symbolic hotkeys are unsupported on Windows")
        self._events.append(("symbolic_hotkey", name))

    def set_clipboard(self, text: str) -> None:
        self._run_ps(_READ_TEXT + "Set-Clipboard -Value $text", text=text)
        self._events.append(("clipboard", text))

    def sleep_ms(self, ms: float) -> None:
        self._events.append(("sleep", ms))
        if not self.dry_run and ms > 0:
            time.sleep(ms / 1000.0)
