import base64
import os
import struct
import subprocess

import pytest

from scubadive.platforms import detect_platform, get_platform
from scubadive.platforms import linux as linux_mod
from scubadive.platforms.base import DisplayInfo, MemoryPlatform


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


PNG_1x1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _fake_png(width, height):
    return (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", width, height)
    )


def test_linux_kde_wayland_screenshot_uses_spectacle(monkeypatch):
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    monkeypatch.delenv("DISPLAY", raising=False)

    def fake_which(name):
        return f"/usr/bin/{name}" if name == "spectacle" else None

    monkeypatch.setattr(linux_mod.shutil, "which", fake_which)

    def fake_run(args, **kwargs):
        assert args[0] == "spectacle"
        path = args[args.index("-o") + 1]
        with open(path, "wb") as fh:
            fh.write(PNG_1x1)
        return subprocess.CompletedProcess(args, 0, b"", b"")

    monkeypatch.setattr(linux_mod, "_run", fake_run)

    p = get_platform("linux")
    monkeypatch.setattr(
        p,
        "displays",
        lambda: [
            DisplayInfo(
                id="main", x=0, y=0, width=1920, height=1080, primary=True
            )
        ],
    )
    shot = p.screenshot()
    assert shot.png.startswith(b"\x89PNG")
    assert shot.source == "spectacle"
    assert p.capabilities.screenshots is True


def test_crop_png_unchanged_without_imagemagick(monkeypatch):
    monkeypatch.setattr(linux_mod.shutil, "which", lambda name: None)
    p = get_platform("linux", dry_run=True)
    png = _fake_png(5760, 1080)
    display = DisplayInfo(id="main", x=0, y=0, width=1920, height=1080)
    assert p._crop_png(png, display) == png


def test_crop_png_uses_geometry(monkeypatch):
    monkeypatch.setattr(
        linux_mod.shutil,
        "which",
        lambda name: "/usr/bin/magick" if name == "magick" else None,
    )
    calls = {}

    def fake_run(args, **kwargs):
        calls["args"] = args
        calls["input"] = kwargs.get("input")
        return subprocess.CompletedProcess(args, 0, b"cropped", b"")

    monkeypatch.setattr(linux_mod, "_run", fake_run)
    p = get_platform("linux", dry_run=True)
    png = _fake_png(5760, 1080)
    display = DisplayInfo(id="main", x=1920, y=0, width=1920, height=1080)
    out = p._crop_png(png, display)
    assert out == b"cropped"
    assert calls["args"] == [
        "/usr/bin/magick",
        "png:-",
        "-crop",
        "1920x1080+1920+0",
        "+repage",
        "png:-",
    ]
    assert calls["input"] == png


def test_linux_ydotool_failure_is_reported(monkeypatch):
    from scubadive.commands import parse_command
    from scubadive.executor import DesktopExecutor
    from scubadive.geometry import Picture
    from scubadive.platforms.base import PlatformError

    monkeypatch.setattr(
        linux_mod.shutil, "which", lambda name: "/usr/bin/ydotool" if name == "ydotool" else None
    )
    monkeypatch.delenv("DISPLAY", raising=False)
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(
            args, 2, b"", b"failed to connect socket `/tmp/.ydotool_socket'"
        )

    monkeypatch.setattr(linux_mod, "_run", fake_run)
    platform = linux_mod.LinuxPlatform()
    with pytest.raises(PlatformError, match="ydotoold"):
        platform._ydo("click", "0xC0")

    executor = DesktopExecutor(platform)
    results = executor.execute_reply(
        [parse_command("click"), parse_command("click")], Picture(1920, 1080)
    )
    assert not results[0].ok and "ydotoold" in results[0].error
    assert results[1].detail.get("skipped")
