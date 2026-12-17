"""Live checks for a disposable Linux X server only. See the CI Xvfb step."""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory


def require_fixture() -> None:
    display = re.fullmatch(r":(\d+)", os.getenv("DISPLAY", ""))
    if (
        not __debug__
        or sys.platform != "linux"
        or os.getenv("SCUBADIVE_ISOLATED_X11") != "1"
        or not display
        or os.getenv("WAYLAND_DISPLAY")
    ):
        raise SystemExit("Requires SCUBADIVE_ISOLATED_X11=1 on an isolated virtual X server")
    try:
        pid = int(Path(f"/tmp/.X{display[1]}-lock").read_text())
        server = Path(f"/proc/{pid}/comm").read_text().strip()
    except (OSError, ValueError) as exc:
        raise SystemExit("Cannot verify virtual X server") from exc
    if server not in {"Xvfb", "Xvnc", "Xtigervnc"}:
        raise SystemExit("Refusing a non-virtual display")


def execute(commands: str, *, vision: bool = False) -> subprocess.CompletedProcess:
    args = [sys.executable, "-I", "-m", "scubadive", "exec", "--live", "--platform", "linux"]
    if vision:
        args.append("--vision")
    return subprocess.run(args, input=commands, text=True, capture_output=True, timeout=30, check=False)


def check_capture(root) -> None:
    import tkinter as tk

    from scubadive import get_platform

    result = execute("screenshot\nscreenshotRegion 50,125,90,150", vision=True)
    assert result.returncode == 0, result
    full, crop = result.stdout.splitlines()
    for line, command, region in (
        (full, "screenshot", None),
        (crop, "screenshotRegion 50,125,90,150", [50, 125, 90, 150]),
    ):
        status, raw, detail = line.split("\t", 2)
        assert (status, raw) == ("ok", command), line
        info = json.loads(detail)
        assert info["bytes"] > 0 and info["simulated"] is False, info
        assert info["display_id"] and info.get("region") == region, info
        assert (info["effect"], info["evidence"]) == ("local", "none"), info
        print(line)

    platform = get_platform("linux")
    for shot, size, origin in (
        (platform.screenshot(), (800, 600), (50, 125)),
        (platform.screenshot_region((50, 125, 40, 25)), (40, 25), (0, 0)),
    ):
        assert shot.display_id and (shot.picture.width, shot.picture.height) == size
        assert shot.png.startswith(b"\x89PNG\r\n\x1a\n")
        image = tk.PhotoImage(master=root, data=shot.png, format="png")
        assert (image.width(), image.height()) == size
        x, y = origin
        assert image.get(x, y) == image.get(x + 39, y + 24) == (26, 97, 201)
        print(f"Decoded {len(shot.png)} bytes, {size}, expected marker pixels at {origin}")


def exercise(root, tmp: Path) -> None:
    import tkinter as tk

    submitted = []
    root.geometry("320x200+0+0")
    entry = tk.Entry(root)
    entry.place(x=20, y=20, width=200, height=40)
    button = tk.Button(root, text="Submit", command=lambda: submitted.append(entry.get()))
    button.place(x=20, y=80, width=120, height=40)
    tk.Frame(root, bg="#1a61c9").place(x=50, y=125, width=40, height=25)
    root.update()

    # Restrict discovery to the intended helpers, even on a fully provisioned runner.
    for tool in ("xrandr", "xdotool", "import"):
        target = shutil.which(tool)
        if not target:
            raise SystemExit(f"Missing fixture dependency: {tool}")
        (tmp / tool).symlink_to(target)
    os.environ.update(PATH=str(tmp), XDG_SESSION_TYPE="x11")
    denied = execute("screenshot")
    assert denied.returncode == 1 and "--vision" in denied.stdout + denied.stderr, denied
    for mode in ("x11", "mixed"):
        if mode == "mixed":
            # Poison probes make even a failed Wayland attempt followed by fallback visible.
            for name in ("ydotool", "wtype", "grim", "hyprctl"):
                probe = tmp / name
                probe.write_text('#!/bin/sh\necho "$0" >> "$HOME/attempted"\nexit 23\n')
                probe.chmod(0o700)
                assert shutil.which(name), probe
        submitted.clear()
        entry.delete(0, "end")
        root.focus_force()
        root.update()
        with ThreadPoolExecutor(max_workers=1) as pool:
            run = pool.submit(execute, f"click 80,40\ntext {mode}\nclick 80,100")
            while not run.done():
                root.update()
                time.sleep(0.01)
            result = run.result()
        root.update()
        assert result.returncode == 0 and submitted == [mode], (result, submitted)
        print(f"{mode}: button received {submitted!r}")
        check_capture(root)
        assert not (tmp / "attempted").exists(), "X11 invoked a Wayland helper"

    missing = tmp / "missing"
    missing.mkdir()
    (missing / "xrandr").symlink_to(tmp / "xrandr")
    os.environ["PATH"] = str(missing)
    for command, tool in (("click 80,100", "xdotool"), ("screenshot", "scrot")):
        result = execute(command, vision=command == "screenshot")
        assert result.returncode == 1 and tool in result.stdout, result
        assert result.stdout.startswith(f"error\t{command}\t"), result
        print(f"Missing helper refused: {result.stdout.strip()}")
    root.update()
    assert submitted == ["mixed"], submitted


def main() -> None:
    require_fixture()
    import tkinter as tk

    with TemporaryDirectory() as tmp:
        config = Path(tmp) / "config.toml"
        config.touch()
        os.environ.update(HOME=tmp, SCUBADIVE_CONFIG=str(config))
        root = tk.Tk()
        try:
            exercise(root, Path(tmp))
        finally:
            root.destroy()


if __name__ == "__main__":
    main()
