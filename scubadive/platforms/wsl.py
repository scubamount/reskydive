"""WSL backend: drives Windows through PowerShell / User32 interop.

Display size comes from the Windows virtual screen metric, screenshots use
System.Drawing, and input uses User32 SendInput, SetCursorPos,
mouse_event and keybd_event via powershell.exe. Falls back to recorded
actions when powershell.exe is unavailable (e.g. tests on mac/Linux).
"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import time
from typing import Any

from .base import DisplayInfo, PlatformCapabilities, PointerState, Screenshot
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
    "command": 0x5B, "cmd": 0x5B, "win": 0x5B,
    "minus": 0xBD, "equal": 0xBB, "comma": 0xBC, "period": 0xBE, "slash": 0xBF,
    "semicolon": 0xBA, "apostrophe": 0xDE, "grave": 0xC0, "left_bracket": 0xDB,
    "right_bracket": 0xDD, "backslash": 0xDC,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
    "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
}
MOUSE_EVENT = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}
# Characters whose Windows virtual key code differs from ord(upper(ch)).
CHAR_VK = {
    ",": 0xBC, ".": 0xBE, "/": 0xBF, ";": 0xBA, "'": 0xDE, "`": 0xC0,
    "[": 0xDB, "]": 0xDD, "\\": 0xDC, "-": 0xBD, "=": 0xBB, " ": 0x20,
    "\n": 0x0D, "\t": 0x09,
}


def _powershell() -> str | None:
    if os.name == "nt":
        return shutil.which("powershell") or shutil.which("pwsh")
    return shutil.which("powershell.exe") or shutil.which("pwsh.exe")


class WSLPlatform:
    name = "wsl"

    def __init__(self, *, dry_run: bool = False, **_: Any):
        self.dry_run = dry_run
        self._ps = _powershell()
        self._x = 0.0
        self._y = 0.0
        self._events: list[tuple] = []
        self.capabilities = PlatformCapabilities(
            name="wsl",
            symbolic_hotkeys=False,
            confirm=True,
            local_mac=False,
            ink=True,
            drawings=True,
            screenshots=self._ps is not None,
            key_names=tuple(VK_CODES),
            can_key_text=True,
        )

    def _run_ps(self, script: str, timeout: float = 15) -> tuple[int, bytes]:
        if self.dry_run or not self._ps:
            return (0, b"")
        try:
            proc = subprocess.run(
                [self._ps, "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True, timeout=timeout, check=False,
            )
            return proc.returncode, proc.stdout
        except (OSError, subprocess.SubprocessError):
            return (1, b"")

    def displays(self) -> list[DisplayInfo]:
        code, out = self._run_ps(
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen; "
            "Write-Output \"$($b.Width) $($b.Height)\""
        )
        if code == 0 and out.strip():
            try:
                w, h = (float(x) for x in out.decode().strip().split()[:2])
                if w > 0 and h > 0:
                    return [DisplayInfo(id="main", x=0, y=0, width=w, height=h, primary=True)]
            except ValueError:
                pass
        return [DisplayInfo(id="main", x=0, y=0, width=1920, height=1080, primary=True)]

    def picture(self, display_id: str = "") -> Picture:
        return self.displays()[0].picture()

    def screenshot(self, display_id: str = "") -> Screenshot:
        pic = self.picture(display_id)
        png = b""
        if not self.dry_run and self._ps:
            script = (
                "Add-Type -AssemblyName System.Windows.Forms;"
                "Add-Type -AssemblyName System.Drawing;"
                "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen;"
                "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height;"
                "$g=[System.Drawing.Graphics]::FromImage($bmp);"
                "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size);"
                "$ms=New-Object System.IO.MemoryStream;"
                "$bmp.Save($ms,[System.Drawing.Imaging.ImageFormat]::Png);"
                "[Console]::Out.Write([Convert]::ToBase64String($ms.ToArray()))"
            )
            code, out = self._run_ps(script, timeout=20)
            if code == 0 and out.strip():
                try:
                    png = base64.b64decode(out.strip())
                except Exception:
                    png = b""
        return Screenshot(picture=pic, png=png, display_id=display_id or "main", source="powershell")

    def pointer(self) -> PointerState:
        code, out = self._run_ps(
            "Add-Type -Namespace W -Name U -MemberDefinition '"
            "[StructLayout(LayoutKind.Sequential)] public struct P { public int X, Y; } "
            "[DllImport(\"user32.dll\")] public static extern bool GetCursorPos(out P p);';"
            "$p=New-Object W.U+P; [void][W.U]::GetCursorPos([ref]$p);"
            "Write-Output \"$($p.X) $($p.Y)\""
        )
        if code == 0 and out.strip():
            try:
                x, y = (float(v) for v in out.decode().strip().split()[:2])
                self._x, self._y = x, y
            except ValueError:
                pass
        return PointerState(self._x, self._y, "main")

    def move_to(self, x: float, y: float, duration_ms: float = 0.0) -> None:
        self._events.append(("move", x, y, duration_ms))
        self._x, self._y = x, y
        self._run_ps(
            "Add-Type -Namespace W -Name U -MemberDefinition '"
            "[DllImport(\"user32.dll\")] public static extern bool SetCursorPos(int x, int y);';"
            f"[void][W.U]::SetCursorPos({int(x)}, {int(y)})"
        )

    def _mouse(self, down: int, up: int, count: int) -> None:
        # Keep successive clicks within the Windows double-click interval.
        pair = (
            f"[ScubaInput.Native]::mouse_event({down},0,0,0,[UIntPtr]::Zero);"
            f"[ScubaInput.Native]::mouse_event({up},0,0,0,[UIntPtr]::Zero);"
        )
        self._run_ps(_INPUT_TYPE + pair * count)

    def click(self, button: str = "left", count: int = 1) -> None:
        self._events.append(("click", button, count))
        down, up = MOUSE_EVENT[button]
        if count > 0:
            self._mouse(down, up, count)

    def mouse_down(self, button: str = "left") -> None:
        self._events.append(("mouse_down", button))
        self._run_ps(
            "Add-Type -Namespace W -Name U -MemberDefinition '"
            "[DllImport(\"user32.dll\")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, System.UIntPtr e);';"
            f"[W.U]::mouse_event({MOUSE_EVENT[button][0]},0,0,0,[UIntPtr]::Zero)"
        )

    def mouse_up(self, button: str = "left") -> None:
        self._events.append(("mouse_up", button))
        self._run_ps(
            "Add-Type -Namespace W -Name U -MemberDefinition '"
            "[DllImport(\"user32.dll\")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, System.UIntPtr e);';"
            f"[W.U]::mouse_event({MOUSE_EVENT[button][1]},0,0,0,[UIntPtr]::Zero)"
        )

    def scroll(self, dy: int, dx: int = 0) -> None:
        self._events.append(("scroll", dy, dx))
        self._run_ps(
            "Add-Type -Namespace W -Name U -MemberDefinition '"
            "[DllImport(\"user32.dll\")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, System.UIntPtr e);';"
            f"[W.U]::mouse_event(0x0800,0,0,{int(dy) & 0xFFFFFFFF},[UIntPtr]::Zero)"
        )

    def _vk(self, key: str) -> int:
        low = key.lower()
        if low in VK_CODES:
            return VK_CODES[low]
        if len(key) == 1:
            if key in CHAR_VK:
                return CHAR_VK[key]
            return ord(key.upper())
        raise ValueError(f"key {key!r} is unavailable in the current keyboard layout. Use text for literal text.")

    def _key_event(self, vk: int, up: bool) -> None:
        self._run_ps(
            "Add-Type -Namespace W -Name U -MemberDefinition '"
            "[DllImport(\"user32.dll\")] public static extern void keybd_event(byte b, byte s, uint f, System.UIntPtr e);';"
            f"[W.U]::keybd_event({vk},0,{2 if up else 0},[UIntPtr]::Zero)"
        )

    def key_down(self, key: str, modifiers: list[str] | None = None) -> None:
        self._events.append(("key_down", key, tuple(modifiers or [])))
        for m in modifiers or []:
            self._key_event(self._vk(m), False)
        self._key_event(self._vk(key), False)

    def key_up(self, key: str, modifiers: list[str] | None = None) -> None:
        self._events.append(("key_up", key, tuple(modifiers or [])))
        self._key_event(self._vk(key), True)
        for m in reversed(modifiers or []):
            self._key_event(self._vk(m), True)

    def type_text(self, text: str) -> None:
        self._events.append(("type_text", text))
        for start in range(0, len(text), 200):
            chunk = text[start:start + 200]
            self._run_ps(_text_script(chunk))

    def symbolic_hotkey(self, name: str) -> None:
        self._events.append(("symbolic_hotkey", name))

    def set_clipboard(self, text: str) -> None:
        self._events.append(("clipboard", text))
        escaped = text.replace("'", "''")
        self._run_ps(f"Set-Clipboard -Value '{escaped}'")

    def sleep_ms(self, ms: float) -> None:
        self._events.append(("sleep", ms))
        if not self.dry_run and ms > 0:
            time.sleep(ms / 1000.0)


_INPUT_TYPE = r"""Add-Type -Namespace ScubaInput -Name Native -MemberDefinition @'
[StructLayout(LayoutKind.Sequential)]
public struct KEYBDINPUT {
    public ushort wVk, wScan;
    public uint dwFlags, time;
    public System.UIntPtr dwExtraInfo;
}

[StructLayout(LayoutKind.Sequential)]
public struct MOUSEINPUT {
    public int dx, dy;
    public uint mouseData, dwFlags, time;
    public System.UIntPtr dwExtraInfo;
}

[StructLayout(LayoutKind.Explicit)]
public struct InputUnion {
    [FieldOffset(0)] public MOUSEINPUT mi;
    [FieldOffset(0)] public KEYBDINPUT ki;
}

[StructLayout(LayoutKind.Sequential)]
public struct INPUT {
    public uint type;
    public InputUnion u;
}

[DllImport("user32.dll")]
public static extern uint SendInput(uint count, INPUT[] inputs, int cbSize);

[DllImport("user32.dll")]
public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, System.UIntPtr extra);

public static void TypeText(string text) {
    const uint INPUT_KEYBOARD = 1, KEYEVENTF_UNICODE = 0x0004, KEYEVENTF_KEYUP = 0x0002;
    const ushort VK_RETURN = 0x0D, VK_TAB = 0x09;
    INPUT[] inputs = new INPUT[text.Length * 2];
    int count = 0;
    foreach (char ch in text) {
        if (ch == '\r') continue;
        INPUT key = new INPUT();
        key.type = INPUT_KEYBOARD;
        if (ch == '\n' || ch == '\t') {
            key.u.ki.wVk = ch == '\n' ? VK_RETURN : VK_TAB;
        } else {
            key.u.ki.wScan = ch;
            key.u.ki.dwFlags = KEYEVENTF_UNICODE;
        }
        inputs[count++] = key;
        key.u.ki.dwFlags |= KEYEVENTF_KEYUP;
        inputs[count++] = key;
    }
    if (count > 0) SendInput((uint)count, inputs, Marshal.SizeOf(typeof(INPUT)));
}
'@
"""


def _text_script(chunk: str) -> str:
    encoded = base64.b64encode(chunk.encode("utf-8")).decode("ascii")
    return (
        _INPUT_TYPE
        + f"$text=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{encoded}'));"
        "[ScubaInput.Native]::TypeText($text)"
    )
