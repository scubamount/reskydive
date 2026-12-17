import base64
import shutil
import string
import struct
import subprocess
import sys
import zlib
from pathlib import Path
from unittest.mock import Mock

import pytest

from scubadive.commands import parse_command
from scubadive.executor import DesktopExecutor
from scubadive.geometry import Picture
from scubadive.platforms import get_platform


@pytest.fixture
def run(monkeypatch):
    monkeypatch.setenv("DISPLAY", ":99")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-fixture")
    monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
    monkeypatch.setattr(shutil, "which", lambda tool: tool)
    helper = Mock(return_value=subprocess.CompletedProcess([], 0, b""))
    monkeypatch.setattr(subprocess, "run", helper)
    return helper


@pytest.mark.parametrize("name", ["linux", "macos", "windows", "wsl"])
def test_explicit_dry_run_never_probes_or_dispatches(name, run, monkeypatch):
    monkeypatch.setattr(shutil, "which", Mock(side_effect=AssertionError("tool lookup")))
    monkeypatch.setitem(sys.modules, "Quartz", None)
    platform = get_platform(name, dry_run=True)
    executor = DesktopExecutor(platform)
    commands = [parse_command(c) for c in ("click 4,9", "press ctrl+k", "text Hello!", "scroll 20,-10")]
    results = executor.execute_reply(commands, platform.picture())
    assert len(results) == len(commands) and all(r.ok for r in results)
    assert (platform.pointer().x, platform.pointer().y) == (4, 9)
    with pytest.raises(OSError, match="dry"):
        platform.screenshot()
    run.assert_not_called()


@pytest.mark.parametrize("method,args", [("move_to", (1, 2)), ("click", ()), ("key_down", ("k",)),
                                          ("type_text", ("hi",)), ("set_clipboard", ("hi",))])
def test_linux_requires_session_helper_and_zero_exit(method, args, run, monkeypatch):
    run.return_value = subprocess.CompletedProcess([], 7, b"", b"sensitive")
    with pytest.raises(OSError, match="7") as error:
        getattr(get_platform("linux"), method)(*args)
    assert "sensitive" not in str(error.value)
    monkeypatch.setattr(shutil, "which", lambda tool: None)
    with pytest.raises(OSError):
        getattr(get_platform("linux"), method)(*args)


def test_x11_uses_only_x11_tools_and_both_scroll_axes(run):
    p = get_platform("linux")
    p.click("right")
    p.type_text("--literal 'A$é")
    p.scroll(-120, 60)
    p.set_clipboard("text")
    commands = [call.args[0] for call in run.call_args_list]
    assert commands[0][0] == "xdotool" and commands[0][-1] == "3"
    assert commands[1][-2:] == ["--", "--literal 'A$é"]
    assert commands[2:4] == [["xdotool", "click", "--repeat", "2", "5"],
                             ["xdotool", "click", "--repeat", "1", "7"]]
    assert commands[4][0] == "xclip"
    assert run.call_args.kwargs["input"] == b"text"


def test_wayland_never_uses_xwayland_or_guesses_an_unknown_key(run, monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    p = get_platform("linux")
    assert set(string.ascii_lowercase) <= set(p.capabilities.key_names)
    p.key_down("k", ["ctrl"])
    p.key_up("k", ["ctrl"])
    p.mouse_down("right")
    p.mouse_up("right")
    assert [call.args[0] for call in run.call_args_list] == [
        ["ydotool", "key", "29:1", "37:1"], ["ydotool", "key", "37:0", "29:0"],
        ["ydotool", "click", "0x41"], ["ydotool", "click", "0x81"],
    ]
    with pytest.raises(ValueError):
        p.key_down("ä")
    p.type_text("--hi!🎈")
    assert run.call_args.args[0] == ["wtype", "-"]
    assert run.call_args.kwargs["input"] == "--hi!🎈".encode()
    p.set_clipboard("text")
    assert run.call_args.args[0][0] == "wl-copy"
    with pytest.raises(OSError, match="scroll"):
        p.scroll(100, -10)
    assert all("mousemove" not in call.args[0] for call in run.call_args_list)


def test_headless_linux_cannot_dispatch(run, monkeypatch):
    monkeypatch.delenv("DISPLAY")
    monkeypatch.delenv("WAYLAND_DISPLAY")
    p = get_platform("linux")
    assert not p.capabilities.screenshots and not p.capabilities.can_key_text
    with pytest.raises(OSError):
        p.click()
    run.assert_not_called()


def png(width, height):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = (b"\0" + b"\xff\x00\x00" * width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


def x11_capture(run, data, status=0):
    def helper(args, **kwargs):
        if args[0] == "xrandr":
            return subprocess.CompletedProcess(args, 0, b"Screen 0: minimum 1 x 1, current 80 x 60, maximum 80 x 60\n"
                                                        b"default connected primary 80x60+0+0")
        return subprocess.CompletedProcess(args, status, data)
    run.side_effect = helper


def test_x11_capture_with_grim_installed_and_exact_crop(run):
    p = get_platform("linux")
    x11_capture(run, png(80, 60))
    shot = p.screenshot()
    assert shot.png == png(80, 60) and shot.picture == Picture(80, 60)
    assert shot.display_id and run.call_args.args[0][0] == "import"
    with pytest.raises(ValueError, match="dimensions"):
        p.screenshot_region((2, 4, 7, 9))
    x11_capture(run, png(7, 9))
    crop = p.screenshot_region((2.0, 4.0, 7.0, 9.0))
    assert crop.picture == Picture(7, 9) and crop.png == png(7, 9)
    assert "7x9+2+4" in run.call_args.args[0]


@pytest.mark.parametrize("data,status", [(b"", 0), (b"not a png", 0), (png(80, 60)[:-6], 0),
                                         (png(80, 60), 3), (png(9, 8), 0)])
def test_x11_rejects_invalid_capture(run, data, status):
    x11_capture(run, data, status)
    with pytest.raises((OSError, ValueError)):
        get_platform("linux").screenshot()


@pytest.mark.parametrize("region", [(-1, 0, 1, 1), (4, 8, 0, 3), (80, 5, 4, 1), (1.5, 0, 1, 1)])
def test_invalid_region_never_launches_capture(run, region):
    x11_capture(run, png(80, 60))
    with pytest.raises(ValueError):
        get_platform("linux").screenshot_region(region)
    assert all(call.args[0][0] == "xrandr" for call in run.call_args_list)


def test_hyprland_scales_points_and_offsets_crop(run, monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monitors = b'[{"name":"DP-1","x":-80,"y":10,"width":160,"height":120,"scale":2}]'
    run.side_effect = [subprocess.CompletedProcess([], 0, monitors),
                       subprocess.CompletedProcess([], 0, png(7, 9))]
    crop = get_platform("linux").screenshot_region((2, 4, 7, 9))
    assert crop.picture == Picture(7, 9) and crop.display_id == "DP-1"
    assert run.call_args.args[0] == ["grim", "-s", "1", "-g", "-78,14 7x9", "-"]


def test_hyprland_pointer_and_moves_use_same_picture_origin(run, monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monitors = b'[{"name":"DP-1","x":-80,"y":10,"width":160,"height":120,"scale":2}]'
    def helper(args, **kwargs):
        if "monitors" in args:
            stdout = monitors
        elif "cursorpos" in args:
            stdout = b'{"x":-78,"y":14}'
        else:
            stdout = b"ok"
        return subprocess.CompletedProcess([], 0, stdout)
    run.side_effect = helper
    p = get_platform("linux")
    ptr = p.pointer()
    assert (ptr.x, ptr.y) == (2, 4)
    p.move_to(5, 6)
    assert run.call_args.args[0] == ["hyprctl", "dispatch", "movecursor", "-75", "16"]


def test_linux_image_clipboard_must_accept_the_png(run):
    x11_capture(run, png(80, 60))
    p = get_platform("linux")
    shot = p.screenshot()
    p.set_clipboard_image(shot)
    assert "image/png" in run.call_args.args[0]
    assert run.call_args.kwargs["input"] == shot.png
    x11_capture(run, b"", 5)
    with pytest.raises(OSError, match="5"):
        p.set_clipboard_image(shot)


@pytest.fixture
def quartz(monkeypatch):
    q = Mock()
    monkeypatch.setitem(sys.modules, "Quartz", q)
    q.CGPreflightPostEventAccess.return_value = True
    q.CGPreflightScreenCaptureAccess.return_value = True
    q.CGGetActiveDisplayList.return_value = (0, [42], 1)
    q.CGMainDisplayID.return_value = 42
    bounds = q.CGDisplayBounds.return_value
    bounds.origin.x, bounds.origin.y = 0, 0
    bounds.size.width, bounds.size.height = 80, 60
    q.CGDisplayModeGetPixelWidth.return_value = 160
    q.CGDisplayModeGetPixelHeight.return_value = 120
    return q


@pytest.mark.parametrize("method,args", [("move_to", (1, 2)), ("mouse_down", ()), ("click", ()),
                                          ("scroll", (44,)), ("key_down", ("k",)), ("type_text", ("Hi",)),
                                          ("screenshot", ())])
def test_macos_requires_quartz(method, args, run, monkeypatch):
    monkeypatch.setitem(sys.modules, "Quartz", None)
    with pytest.raises(OSError, match="Quartz"):
        getattr(get_platform("macos"), method)(*args)
    run.assert_not_called()


def test_macos_permission_denial_prevents_dispatch(quartz, run):
    quartz.CGPreflightPostEventAccess.return_value = False
    quartz.CGPreflightScreenCaptureAccess.return_value = False
    p = get_platform("macos")
    with pytest.raises(PermissionError):
        p.click()
    with pytest.raises(PermissionError):
        p.screenshot()
    quartz.CGEventPost.assert_not_called()
    run.assert_not_called()


def test_macos_right_drag_and_unicode_key_flags(quartz, run):
    p = get_platform("macos")
    p.mouse_down("right")
    p.move_to(8, 9)
    p.mouse_up("right")
    events = [call.args for call in quartz.CGEventCreateMouseEvent.call_args_list]
    assert [e[1] for e in events] == [quartz.kCGEventRightMouseDown, quartz.kCGEventRightMouseDragged,
                                      quartz.kCGEventRightMouseUp]
    assert all(e[-1] == quartz.kCGMouseButtonRight for e in events)
    p.key_down("ctrl")
    p.key_down("k")
    assert quartz.CGEventSetFlags.call_args.args[-1] == 1 << 18
    p.key_up("k")
    p.key_up("ctrl")
    assert quartz.CGEventSetFlags.call_args.args[-1] == 0
    with pytest.raises(ValueError):
        p.key_down("é")
    p.type_text("🎈")
    assert quartz.CGEventKeyboardSetUnicodeString.call_args.args[-2:] == (2, "🎈")


def test_macos_retina_capture_uses_point_rect_and_validates_pixel_size(quartz, run):
    data = png(160, 120)
    def save(args, **kwargs):
        if args[-1].endswith(".png"):
            Path(args[-1]).write_bytes(data)
        return subprocess.CompletedProcess(args, 0, b"not the screenshot")
    run.side_effect = save
    p = get_platform("macos")
    shot = p.screenshot()
    assert shot.picture == Picture(80, 60) and shot.png == data and shot.display_id == "42"
    with pytest.raises(ValueError, match="dimensions"):
        p.screenshot_region((2, 4, 7, 9))
    data = png(14, 18)
    crop = p.screenshot_region((2, 4, 7, 9))
    assert crop.picture == Picture(7, 9) and crop.png == data
    assert "-R2,4,7,9" in run.call_args.args[0]
    assert not Path(run.call_args.args[0][-1]).exists()


def test_macos_rejects_capture_and_clipboard_helper_failures(quartz, run):
    run.return_value = subprocess.CompletedProcess([], 9, b"")
    p = get_platform("macos")
    with pytest.raises(OSError, match="9"):
        p.screenshot()
    with pytest.raises(OSError, match="9"):
        p.set_clipboard("x")


def test_macos_image_clipboard_is_typed_and_checked(quartz, run, monkeypatch):
    from scubadive.platforms import Screenshot

    appkit = Mock()
    monkeypatch.setitem(sys.modules, "AppKit", appkit)
    board = appkit.NSPasteboard.generalPasteboard.return_value
    shot = Screenshot(Picture(7, 9), png(14, 18))
    p = get_platform("macos")
    board.setData_forType_.return_value = False
    with pytest.raises(OSError):
        p.set_clipboard_image(shot)
    board.setData_forType_.return_value = True
    p.set_clipboard_image(shot)
    assert board.setData_forType_.call_args.args == (shot.png, appkit.NSPasteboardTypePNG)
    run.assert_not_called()


@pytest.mark.parametrize("name", ["windows", "wsl"])
@pytest.mark.parametrize("method,args", [("click", ()), ("move_to", (4, 5)), ("scroll", (10,)),
                                          ("key_down", ("a",)), ("type_text", ("test",)),
                                          ("set_clipboard", ("text",)), ("screenshot", ())])
def test_windows_propagates_missing_or_failed_bridge(name, method, args, run, monkeypatch):
    run.return_value = subprocess.CompletedProcess([], 11, b"", b"sensitive")
    with pytest.raises(OSError, match="11") as error:
        getattr(get_platform(name), method)(*args)
    assert "sensitive" not in str(error.value)
    monkeypatch.setattr(shutil, "which", lambda tool: None)
    p = get_platform(name)
    assert not p.capabilities.screenshots and not p.capabilities.can_key_text
    with pytest.raises(OSError, match="PowerShell"):
        getattr(p, method)(*args)


def ps_script(run):
    cmd = run.call_args.args[0]
    assert cmd[-2] == "-EncodedCommand"
    script = base64.b64decode(cmd[-1]).decode("utf-16-le")
    assert "$ErrorActionPreference = 'Stop'" in script
    return script


@pytest.mark.parametrize("name", ["windows", "wsl"])
def test_windows_literal_unicode_is_data_not_powershell_or_keycodes(name, run):
    text = "aA $() ` ' ! + {} 🎈你好"
    p = get_platform(name)
    p.type_text(text)
    assert run.call_count == 1
    script = ps_script(run)
    assert text not in script and "KEYEVENTF_UNICODE" in script
    assert "SendInput" in script and "!= events.Length" in script
    assert base64.b64decode(run.call_args.kwargs["input"]).decode("utf-16-le") == text
    p.set_clipboard(text)
    assert text not in ps_script(run)
    assert base64.b64decode(run.call_args.kwargs["input"]).decode("utf-16-le") == text
    with pytest.raises(ValueError):
        p.key_down("🎈")


@pytest.mark.parametrize("name", ["windows", "wsl"])
def test_windows_scroll_and_cursor_use_signed_virtual_coordinates(name, run):
    p = get_platform(name)
    p.scroll(-120, 30)
    script = ps_script(run)
    assert "Mouse(0x0800, -120)" in script and "Mouse(0x1000, 30)" in script
    p.move_to(7, 8)
    script = ps_script(run)
    assert "SetCursorPos" in script and "$b.X + 7" in script and "$b.Y + 8" in script
    run.return_value = subprocess.CompletedProcess([], 0, b"-73 3 -80 -5")
    ptr = p.pointer()
    assert (ptr.x, ptr.y) == (7, 8)


@pytest.mark.parametrize("name", ["windows", "wsl"])
def test_windows_screenshot_virtual_origin_and_region(name, run):
    p = get_platform(name)
    bounds = subprocess.CompletedProcess([], 0, b"-80 -5 120 60")
    run.side_effect = [bounds, bounds, subprocess.CompletedProcess([], 0, base64.b64encode(png(7, 9)))]
    display = p.displays()[0]
    assert (display.x, display.y, display.width, display.height) == (-80, -5, 120, 60)
    crop = p.screenshot_region((2, 4, 7, 9))
    assert crop.picture == Picture(7, 9) and crop.png == png(7, 9)
    script = ps_script(run)
    assert "CopyFromScreen(-78, -1," in script
    run.side_effect = [bounds, subprocess.CompletedProcess([], 0, b"invalid")]
    with pytest.raises(ValueError):
        p.screenshot()
    run.side_effect = [bounds, subprocess.CompletedProcess([], 0, base64.b64encode(png(120, 60)))]
    with pytest.raises(ValueError, match="dimensions"):
        p.screenshot_region((2, 4, 7, 9))


@pytest.mark.parametrize("name", ["linux", "macos", "windows", "wsl"])
def test_absent_region_cannot_expand_to_full_capture(name, run, quartz, monkeypatch):
    from scubadive.platforms import DisplayInfo

    platform = get_platform(name)
    monkeypatch.setattr(platform, "displays", lambda: [DisplayInfo("42", 0, 0, 80, 60, True)])
    with pytest.raises(ValueError, match="region"):
        platform.screenshot_region(None)
    run.assert_not_called()


def test_png_with_valid_checksums_but_invalid_pixel_data_is_rejected(run, monkeypatch):
    monkeypatch.setattr(zlib, "compress", lambda _: b"not a zlib stream")
    x11_capture(run, png(80, 60))
    with pytest.raises(ValueError, match="PNG"):
        get_platform("linux").screenshot()


def test_x11_scrot_uses_private_path_and_point_geometry(run, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda tool: tool if tool in ("xrandr", "scrot") else None)

    def helper(args, **kwargs):
        if args[0] == "xrandr":
            return subprocess.CompletedProcess(args, 0, b"Screen 0: current 80 x 60")
        assert args[:3] == ["scrot", "-a", "5,6,7,8"]
        path = Path(args[-1])
        assert not path.exists()
        path.write_bytes(png(7, 8))
        return subprocess.CompletedProcess(args, 0, b"")

    run.side_effect = helper
    shot = get_platform("linux").screenshot_region((5, 6, 7, 8))
    assert shot.png == png(7, 8) and shot.picture == Picture(7, 8)
    assert not Path(run.call_args.args[0][-1]).exists()


def test_x11_does_not_expose_literal_text_on_timeout(run):
    run.side_effect = subprocess.TimeoutExpired(["xdotool", "type", "private literal"], 10)
    with pytest.raises(OSError, match="timed out") as error:
        get_platform("linux").type_text("private literal")
    assert error.value.__cause__ is None
