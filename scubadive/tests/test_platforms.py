import os
import string

import pytest

from scubadive.platforms import detect_platform, get_platform
from scubadive.platforms import linux as linux_mod
from scubadive.platforms.base import MemoryPlatform


def test_get_platform_memory():
    p = get_platform("memory", width=800, height=600)
    assert isinstance(p, MemoryPlatform)
    assert p.picture().width == 800
    assert p.displays()[0].width == 800


def test_detect_platform_override(monkeypatch):
    monkeypatch.setenv("SCUBADIVE_PLATFORM", "memory")
    assert detect_platform() == "memory"
    monkeypatch.delenv("SCUBADIVE_PLATFORM")
    assert detect_platform() in ("macos", "linux", "windows", "wsl", "memory")


def test_get_platform_unknown():
    with pytest.raises(ValueError):
        get_platform("plan9")


def test_macos_platform_dry_run():
    p = get_platform("macos", dry_run=True)
    assert p.name == "macos"
    assert p.displays()[0].width > 0
    p.move_to(10, 20)
    p.click("left", 2)
    p.key_down("a")
    p.key_up("a")
    p.type_text("hi")
    lk = [e[0] for e in p._events]
    assert "move" in lk and "click" in lk and "type_text" in lk
    assert p.capabilities.local_mac is True


def test_linux_platform_dry_run():
    p = get_platform("linux", dry_run=True)
    assert p.name == "linux"
    p.move_to(10, 20)
    p.click("right", 1)
    p.mouse_down("left")
    p.mouse_up("left")
    p.scroll(10, -10)
    p.key_down("a")
    p.key_up("a")
    p.type_text("hi")
    p.symbolic_hotkey("show_desktop")
    p.set_clipboard("x")
    assert p.pointer().x == 10 and p.pointer().y == 20
    assert p.capabilities.local_mac is False


def test_wsl_platform_dry_run():
    p = get_platform("wsl", dry_run=True)
    assert p.name == "wsl"
    assert p.displays()[0].width > 0
    p.move_to(5, 6)
    p.click("left", 1)
    p.key_down("a")
    p.key_up("a")
    p.type_text("abc")
    p.scroll(120, 0)
    p.set_clipboard("hello")
    assert p.pointer().x == 5 and p.pointer().y == 6


def test_windows_platform_dry_run():
    p = get_platform("windows", dry_run=True)
    assert p.name == "windows"
    assert p.capabilities.name == "windows"


def test_linux_and_wsl_key_codes():
    linux = get_platform("linux", dry_run=True)
    wsl = get_platform("wsl", dry_run=True)
    letters = "qwertyuiopasdfghjklzxcvbnm"
    codes = [*range(16, 26), *range(30, 39), *range(44, 51)]
    expected = dict(zip(letters, codes))
    for key in string.ascii_lowercase:
        assert linux._code(key) == expected[key]
        assert wsl._vk(key) == ord(key.upper())
    for key, code, vk in [
        ("alt", 56, 0x12), ("super", 125, 0x5B), ("escape", 1, 0x1B),
        ("f5", 63, 0x74), ("pageup", 104, 0x21), ("insert", 110, 0x2D),
        ("end", 107, 0x23), ("meta", 125, 0x5B), ("esc", 1, 0x1B),
    ]:
        assert linux._code(key) == code
        assert wsl._vk(key) == vk


def test_xdotool_keysyms(monkeypatch):
    calls = []
    monkeypatch.setattr(linux_mod, "_run", calls.append)
    p = linux_mod.LinuxPlatform()
    p._has_ydotool = False
    p._has_xdotool = True
    for key, symbol in [
        ("alt", "alt"), ("command", "super"), ("enter", "Return"),
        ("control", "ctrl"), ("escape", "Escape"), ("pageup", "Page_Up"),
        ("f5", "F5"), ("left", "Left"), ("right_ctrl", "Control_R"),
    ]:
        p.key_down(key)
        p.key_up(key)
        assert calls[-2:] == [
            ["xdotool", "keydown", symbol], ["xdotool", "keyup", symbol]
        ]


@pytest.mark.parametrize("button,index", [("left", 0), ("right", 1), ("middle", 2)])
def test_ydotool_mouse_argv(monkeypatch, button, index):
    calls = []
    monkeypatch.setattr(linux_mod, "_run", calls.append)
    p = linux_mod.LinuxPlatform()
    p._has_ydotool = True
    p.mouse_down(button)
    p.move_to(10, 20)
    p.mouse_up(button)
    p.click(button)
    p.scroll(-3, 2)
    assert calls == [
        ["ydotool", "click", f"0x4{index}"],
        ["ydotool", "mousemove", "--absolute", "-x", "10", "-y", "20"],
        ["ydotool", "click", f"0x8{index}"],
        ["ydotool", "click", f"0xC{index}"],
        ["ydotool", "mousemove", "--wheel", "-x", "2", "-y", "-3"],
    ]


def test_ydotool_hotkey_argv(monkeypatch):
    calls = []
    monkeypatch.setattr(linux_mod, "_run", calls.append)
    p = linux_mod.LinuxPlatform()
    p._has_ydotool = True
    p._has_xdotool = False
    p.symbolic_hotkey("spotlight")
    assert calls == [["ydotool", "key", "125:1", "57:1", "57:0", "125:0"]]
