import base64
import re

import pytest

from scubadive.platforms import detect_platform, get_platform
from scubadive.platforms.base import MemoryPlatform
from scubadive.platforms.wsl import WSLPlatform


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


@pytest.fixture
def wsl_scripts(monkeypatch):
    p = WSLPlatform()
    scripts = []
    monkeypatch.setattr(p, "_run_ps", scripts.append)
    return p, scripts


def _script_text(script):
    match = re.search(r"FromBase64String\('([^']+)'\)", script)
    assert match
    return base64.b64decode(match.group(1), validate=True).decode("utf-8")


class TestWSLInput:
    def test_type_text_one_call(self, wsl_scripts):
        p, scripts = wsl_scripts
        text = "Hello, World!\n"
        p.type_text(text)
        assert len(scripts) == 1
        assert "SendInput" in scripts[0]
        assert base64.b64encode(text.encode()).decode() in scripts[0]
        assert p._events == [("type_text", text)]

    def test_type_text_chunks(self, wsl_scripts):
        p, scripts = wsl_scripts
        text = "a" * 199 + "🐠" + "b" * 250
        p.type_text(text)
        assert len(scripts) == 3
        assert [_script_text(s) for s in scripts] == [text[:200], text[200:400], text[400:]]

    def test_type_text_round_trip(self, wsl_scripts):
        p, scripts = wsl_scripts
        text = "Café ' \" $()\t\r\n"
        p.type_text(text)
        assert _script_text(scripts[0]) == text
        assert text not in scripts[0]

    def test_double_click_one_call(self, wsl_scripts):
        p, scripts = wsl_scripts
        p.click("left", 2)
        assert len(scripts) == 1
        assert re.findall(r"::mouse_event\((\d+),", scripts[0]) == ["2", "4", "2", "4"]
        assert p._events == [("click", "left", 2)]


def test_windows_platform_dry_run():
    p = get_platform("windows", dry_run=True)
    assert p.name == "windows"
    assert p.capabilities.name == "windows"
