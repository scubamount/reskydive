# Platforms and evidence

`python3 -m scubadive platforms` lists adapters. The star marks the selected
platform. It does not test a display, send input or ask for permissions.
`exec`, `run` and `Session` default to memory input even on a machine with
native helpers installed. Check [permissions and migration](recipes.md) first.

## What is tested

| Target | Check | What that check cannot prove |
| --- | --- | --- |
| Memory | Two-click [installed-wheel test](../tools/smoke_install.py) and [record tests](../scubadive/tests/test_records.py) | Native input, visible effects or model understanding |
| Linux X11 | [Private X server fixture](../tools/smoke_x11.py): Tk field, button callback, decoded capture and crop pixels, missing helpers | Wayland, another display server or a physical desktop |
| Linux Wayland | [Adapter tests](../scubadive/tests/test_native_adapters.py) with controlled helpers | Compositor access, real shortcut delivery or capture permissions |
| macOS | Adapter tests and package installation are separate from live use | Accessibility and Screen Recording permissions, real input or Retina mapping |
| Windows | Adapter tests and a Windows packaging job | Which window receives input, Unicode delivery or real monitor geometry |
| WSL | Tests of the shared Windows bridge | A real WSL process changing a Windows application |

The [CI definition](../.github/workflows/ci.yml) describes checks, not their
results. Look up the [run for the revision](https://github.com/scubamount/scubadive/actions/workflows/ci.yml)
before relying on a row. Only the Linux X11 fixture is designed to operate a
real test window. Native macOS, Windows, WSL and Wayland remain unverified.
A skipped or unavailable job gives no evidence. Require a passing matrix on
the exact commit before tagging a preview. Never run untrusted PR code on a
personal desktop to fill a missing row.

## Choosing an adapter

For an explicit native operation, the CLI uses `--platform`, then the config
`platform`, then detection. `detect_platform()` checks `SCUBADIVE_PLATFORM`
before using the OS and WSL markers. A library call to `get_platform(name)`
selects an adapter directly. With `dry_run=True`, session records retain the
adapter name but mark successful actions `simulated`. The session does not
call the app observer. A dry run cannot prove helper or permission availability.

| Adapter | Native requirements and limits |
| --- | --- |
| `linux` on X11 | An X display, `xdotool` for input, `xrandr` or `xdotool` for geometry, ImageMagick `import` or `scrot` for capture. Installing `grim` does not make it an X11 capture tool. |
| `linux` on Wayland | Hyprland geometry and pointer access through `hyprctl`. `ydotool` requires its input service. Text needs `wtype`, capture needs `grim`. Wheel scrolling is unavailable. |
| `macos` | PyObjC Quartz for geometry and input, `screencapture` for PNGs, AppKit for image clipboard. The OS can deny input or capture. |
| `windows` | Windows PowerShell or PowerShell Core, User32 and System.Drawing. No image clipboard operation. |
| `wsl` | Windows executable interop and an interactive Windows session. The target is Windows, not a Linux window. No image clipboard operation. |
| `memory` | Virtual pointer, key and mouse state and an event list. No desktop pixels. |

The `PlatformCapabilities` flags are operation hints. A present executable
can still fail. Native adapters reject unsupported symbolic hotkeys. Capture
commands use picture points, which can differ from the pixel dimensions of a
PNG. A requested region must be inside the picture and have positive area.

## How to qualify another desktop

Use a dedicated session and an installed wheel. Record the commit, OS,
interpreter, display scale and adapter. Read back the exact typed text and
button callback from a disposable app. Decode the full image and crop, check
marker pixels and repeat with the helper missing or permission denied. For
WSL, read the result in the Windows app. A successful Python return or a
screenshot of an unrelated window is insufficient.
