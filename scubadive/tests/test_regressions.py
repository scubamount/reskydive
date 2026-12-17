"""End-to-end regressions replayed from real runs on Windows 11 and KDE Wayland.

Each test reproduces a failure observed live (model reply, platform output or
tool error) and checks the session or backend now handles it.
"""

import base64
import re
import subprocess

from scubadive import Config, Session
from scubadive.config import ModelSpec
from scubadive.platforms import linux as linux_mod
from scubadive.platforms import wsl as wsl_mod
from scubadive.platforms.base import MemoryPlatform


class RecordingModel:
    def __init__(self, replies):
        self.replies = list(replies)
        self.spec = ModelSpec(id="recording", provider="script")
        self.calls = []

    def complete(self, messages, **kwargs):
        self.calls.append(list(messages))
        return self.replies.pop(0) if self.replies else ""


class PngPlatform(MemoryPlatform):
    """Memory platform that returns a non-empty screenshot, like a real desktop."""

    def screenshot(self, display_id=""):
        shot = super().screenshot(display_id)
        shot.png = b"\x89PNG\r\n\x1a\nfake"
        return shot


def _session(replies, platform=None, **config):
    model = RecordingModel(replies)
    session = Session(
        model, platform=platform or PngPlatform(), config=Config(**config)
    )
    return session, model


def test_windows_garbled_click_reply_is_retried_not_fatal():
    # Windows run 2: the model glued tool-call syntax onto a click; the run died
    # with "error: expected X,Y, got '845,465call:desktop:click{...}'".
    session, model = _session(
        [
            'click left single 845,465call:desktop:click{button:"left",clicks:1,x:845,y:465}',
            "click left single 845,465",
        ]
    )
    results = session.send("open notepad", max_steps=3)
    assert [r.ok for r in results] == [True]
    assert "could not be parsed" in model.calls[1][-1].content


def test_bracketed_usage_syntax_is_retried():
    # Linux practice run: the model copied the usage brackets from the prompt.
    session, model = _session(["click left [single] [960,540]", "click left single 960,540"])
    results = session.send("click the middle of the screen", max_steps=2)
    assert [r.command.raw for r in results if r.ok] == ["click left single 960,540"]


def test_first_request_carries_a_screenshot():
    # Windows run 1: the first reply clicked blind (no picture on turn one).
    session, model = _session(["move 10,10"])
    session.send("open notepad")
    first_user = [m for m in model.calls[0] if m.role == "user"][0]
    assert first_user.image


def test_task_survives_a_long_run():
    # Windows run 3: after several steps the task fell out of the history window.
    task = "Open Notepad and type exactly: hello from dive"
    session, model = _session(["move 1,1"] * 10, history_turns=2)
    session.send(task, max_steps=10)
    assert len(model.calls) == 10
    for messages in model.calls:
        assert any(task in (m.content or "") for m in messages)


def test_model_is_told_which_commands_failed():
    session, model = _session(["click 99999,99999", "move 1,1"])
    session.send("go", max_steps=2)
    feedback = model.calls[1][-1].content
    assert "-> error" in feedback


def test_windows_typing_is_one_call_with_exact_text(monkeypatch):
    # Windows: 30 PowerShell launches for 15 characters, and capitals lost.
    scripts = []
    platform = wsl_mod.WSLPlatform()
    monkeypatch.setattr(platform, "_run_ps", lambda s, timeout=15: scripts.append(s) or (0, b""))
    text = "Hello from Dive! Testing 1, 2, 3."
    platform.type_text(text)
    assert len(scripts) == 1
    encoded = re.search(r"FromBase64String\('([^']+)'\)", scripts[0]).group(1)
    assert base64.b64decode(encoded).decode("utf-8") == text


def test_kde_wayland_screenshot_is_not_empty(monkeypatch, tmp_path):
    # KDE Plasma Wayland: grim absent, `import` returns nothing -> blind model.
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8 + (1920).to_bytes(4, "big") + (1080).to_bytes(4, "big")
    tools = {"spectacle", "xdotool", "import"}
    monkeypatch.setattr(linux_mod.shutil, "which", lambda n: f"/usr/bin/{n}" if n in tools else None)
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    monkeypatch.delenv("DISPLAY", raising=False)

    def fake_run(args, **kwargs):
        if args[0] == "spectacle":
            with open(args[args.index("-o") + 1], "wb") as fh:
                fh.write(png)
            return subprocess.CompletedProcess(args, 0, b"", b"")
        return subprocess.CompletedProcess(args, 1, b"", b"")

    monkeypatch.setattr(linux_mod, "_run", fake_run)
    shot = linux_mod.LinuxPlatform().screenshot()
    assert shot.png.startswith(b"\x89PNG") and shot.source == "spectacle"


def test_missing_ydotoold_is_an_error_not_a_silent_success(monkeypatch):
    # ydotool installed but daemon not running: clicks did nothing yet reported ok.
    monkeypatch.setattr(
        linux_mod.shutil, "which", lambda n: "/usr/bin/ydotool" if n == "ydotool" else None
    )
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.setattr(
        linux_mod,
        "_run",
        lambda args, **kw: subprocess.CompletedProcess(
            args, 2, b"", b"failed to connect socket"
        ),
    )
    session, model = _session(["click"], platform=linux_mod.LinuxPlatform())
    monkeypatch.setattr(session.platform, "screenshot", PngPlatform().screenshot)
    results = session.send("click", max_steps=1)
    assert not results[0].ok and "ydotoold" in results[0].error


def test_linux_alt_space_resolves(monkeypatch):
    # KDE run: "press alt+space" failed with "key 'alt' is unavailable".
    events = []
    monkeypatch.setattr(
        linux_mod.shutil, "which", lambda n: "/usr/bin/ydotool" if n == "ydotool" else None
    )
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.setattr(
        linux_mod, "_run",
        lambda args, **kw: events.append(args) or subprocess.CompletedProcess(args, 0, b"", b""),
    )
    from scubadive.commands import parse_command
    from scubadive.executor import DesktopExecutor
    from scubadive.geometry import Picture

    results = DesktopExecutor(linux_mod.LinuxPlatform()).execute_reply(
        [parse_command("press alt+space"), parse_command("press ctrl+n")], Picture(1920, 1080)
    )
    assert all(r.ok for r in results), [r.error for r in results]
    assert events and all(a[0] == "ydotool" for a in events)


def test_text_with_apostrophe_is_typed():
    session, model = _session(["text it's done"])
    results = session.send("type it", max_steps=1)
    assert results[0].ok
    assert ("type_text", "it's done") in session.platform.events


def test_windows_double_click_is_one_powershell_call(monkeypatch):
    scripts = []
    platform = wsl_mod.WSLPlatform()
    monkeypatch.setattr(platform, "_run_ps", lambda s, timeout=15: scripts.append(s) or (0, b""))
    from scubadive.commands import parse_command
    from scubadive.executor import DesktopExecutor
    from scubadive.geometry import Picture

    before = len(scripts)
    DesktopExecutor(platform).execute_reply([parse_command("click left double")], Picture(1536, 864))
    click_scripts = [s for s in scripts[before:] if "mouse_event" in s]
    assert len(click_scripts) == 1 and click_scripts[0].count("mouse_event(") >= 4


def test_unknown_key_does_not_leave_ctrl_held(monkeypatch):
    calls = []
    platform = wsl_mod.WSLPlatform()
    monkeypatch.setattr(platform, "key_down", lambda k, modifiers=None: calls.append(("down", k)) or platform._vk(k))
    monkeypatch.setattr(platform, "key_up", lambda k, modifiers=None: calls.append(("up", k)))
    from scubadive.commands import parse_command
    from scubadive.executor import DesktopExecutor
    from scubadive.geometry import Picture

    results = DesktopExecutor(platform).execute_reply(
        [parse_command("press ctrl+notakey")], Picture(1536, 864)
    )
    assert not results[0].ok
    assert ("up", "ctrl") in calls


def test_only_the_newest_screenshot_is_sent():
    session, model = _session(["move 1,1"] * 6, history_turns=8)
    session.send("go", max_steps=6)
    for messages in model.calls:
        assert sum(1 for m in messages if m.image) == 1
