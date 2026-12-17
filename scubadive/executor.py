"""Desktop-control executor.

Executes parsed Scubadive commands against a Platform, keeping the hold/release
state (keys, modifiers, mouse buttons), the drawing/ink stores, the pending
confirmation, and the screenshot state. Error messages mirror the strings
observed in the original app.
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from .commands import Command
from .drawings import DrawingStore
from .geometry import Picture, SPEED_PRESETS
from .platforms.base import Platform, Screenshot
from .store import TaskStore

# "Ordinary pointer moves at rates above [N] points per second move immediately."
FAST_MOVE_THRESHOLD = SPEED_PRESETS["fast"]
# "Ordinary moves on a local capture target use logarithmic timing calibrated
#  to those rates at 600 points."
CALIBRATION_DISTANCE = 600.0


class ExecutorError(Exception):
    """A command could not be executed (holds are released on reply failure)."""


class _Cancelled(ExecutorError):
    """The session closed between two parts of one command."""


@dataclass
class CommandResult:
    command: Command
    ok: bool = True
    error: str = ""
    detail: dict = field(default_factory=dict)

    def to_wire(self) -> dict:
        d: dict = {
            "commandType": self.command.name,
            "command": self.command.raw,
            "ok": self.ok,
        }
        if self.error:
            d["error"] = self.error
        if self.detail:
            d["detail"] = self.detail
        return d


@dataclass
class Confirmation:
    duration_ms: float
    x: float
    y: float
    started_at: float = 0.0
    deadline: float = 0.0
    target_available: bool = True
    cancelled: bool = False


class DesktopExecutor:
    """Executes commands against a Platform and tracks input state."""

    def __init__(
        self,
        platform: Platform,
        drawings: Optional[DrawingStore] = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        local_mac: Optional[bool] = None,
        symbolic_hotkeys_enabled: Optional[bool] = None,
        cursor_speed: str = "balanced",
        allow_capture: bool = False,
        store: TaskStore | None = None,
    ):
        self.platform = platform
        self.drawings = drawings or DrawingStore(platform_picture(platform))
        self.clock = clock
        caps = getattr(platform, "capabilities", None)
        if local_mac is None:
            local_mac = bool(caps.local_mac) if caps is not None else True
        if symbolic_hotkeys_enabled is None:
            symbolic_hotkeys_enabled = (
                bool(caps.symbolic_hotkeys) if caps is not None else True
            )
        self.local_mac = local_mac
        self.symbolic_hotkeys_enabled = symbolic_hotkeys_enabled
        self.cursor_speed = (
            cursor_speed if cursor_speed in SPEED_PRESETS else "balanced"
        )
        self.held_keys: list[str] = []
        self.held_modifiers: list[str] = []
        self.held_buttons: list[str] = []
        self.confirmation: Optional[Confirmation] = None
        self.cancel_requested = threading.Event()
        self.stopped = False
        self.last_error: Optional[str] = None
        self.screenshots: list[Screenshot] = []
        self.screenshot_counter = 0
        self.allow_capture = allow_capture
        self.store = store

    # State helpers
    @property
    def any_held(self) -> bool:
        return bool(self.held_keys or self.held_modifiers or self.held_buttons)

    def release_all(self) -> None:
        failures = []
        interrupt: BaseException | None = None
        for held, lift in ((self.held_keys, self.platform.key_up),
                           (self.held_modifiers, self.platform.key_up),
                           (self.held_buttons, self.platform.mouse_up)):
            for name in reversed(held.copy()):
                try:
                    lift(name)
                except BaseException as exc:  # noqa: BLE001 - finish other releases before propagating an interrupt
                    failures.append(name)
                    if not isinstance(exc, Exception) and interrupt is None:
                        interrupt = exc
                else:
                    held.remove(name)
        if failures:
            self.stopped = True
            if interrupt is not None:
                raise interrupt
            raise ExecutorError("Could not release: " + ", ".join(failures))

    def _picture(self) -> Optional[Picture]:
        try:
            return self.platform.picture()
        except Exception:
            return None

    def _require_picture(self) -> Picture:
        pic = self._picture()
        if pic is None or pic.width <= 0 or pic.height <= 0:
            raise ExecutorError("Skipped command without a current display picture.")
        return pic

    # Command dispatch
    def _check_cancelled(self) -> None:
        if self.cancel_requested.is_set():
            raise _Cancelled("Command interrupted by session close.")

    def execute(self, cmd: Command, picture: Optional[Picture] = None) -> CommandResult:
        """Execute one command. Raises ExecutorError on failure."""
        self.last_error = None
        try:
            self._check_cancelled()
            if self.stopped:
                raise ExecutorError("Executor stopped.")
            capture = cmd.name.startswith("screenshot") or (
                cmd.name == "hotkey" and cmd.key.startswith("screenshot")
            )
            if capture and self.platform.name != "memory" and not self.allow_capture:
                raise ExecutorError("Screen capture requires --vision.")
            handler = getattr(self, f"_exec_{cmd.name}", None)
            if handler is None:
                raise ExecutorError(f"Unsupported Scubadive command {cmd.name}.")
            detail = handler(cmd, picture) or {}
        except BaseException as exc:
            self.confirmation = None
            self.last_error = str(exc) or type(exc).__name__
            try:
                self.release_all()
            except ExecutorError as cleanup:
                if not isinstance(exc, Exception) or isinstance(exc, _Cancelled):
                    exc.add_note(str(cleanup))
                    raise exc from cleanup
                if str(cleanup) != self.last_error:
                    self.last_error += f"; {cleanup}"
                raise ExecutorError(self.last_error) from exc
            if not isinstance(exc, Exception) or isinstance(exc, ExecutorError):
                raise
            raise ExecutorError(self.last_error) from exc
        return CommandResult(command=cmd, ok=True, detail=detail)

    def execute_reply(
        self, commands: list[Command], picture: Optional[Picture] = None, *,
        on_result: Callable[[CommandResult], None] | None = None,
    ) -> list[CommandResult]:
        """Report each attempt before starting the next, including skips and interrupts."""
        results: list[CommandResult] = []
        skipped = "Executor stopped." if self.stopped else ""
        for cmd in commands:
            if skipped:
                result = CommandResult(cmd, False, skipped, {"skipped": True})
            else:
                try:
                    result = self.execute(cmd, picture)
                except _Cancelled as exc:
                    result = CommandResult(cmd, False, str(exc), {"interrupted": True})
                except ExecutorError as exc:
                    result = CommandResult(cmd, False, str(exc))
                    skipped = "The rest of the affected reply was skipped."
                    if not self.any_held:
                        skipped += " All held keys, modifiers, and mouse buttons were released."
                except BaseException:
                    if on_result:
                        on_result(CommandResult(cmd, False, "Interrupted.", {"interrupted": True}))
                    raise
                else:
                    if self.stopped:
                        skipped = "Skipped after hangup."
            results.append(result)
            if on_result:
                try:
                    on_result(result)
                except BaseException:
                    self.confirmation = None
                    self.release_all()
                    raise
            if result.detail.get("interrupted"):
                break
        return results

    # Pointer
    def _move_duration_ms(self, distance: float, speed: Optional[float]) -> float:
        if distance <= 0:
            return 0.0
        if speed is not None:
            if speed > FAST_MOVE_THRESHOLD:
                return 0.0
            return distance / speed * 1000.0
        preset_name = self.cursor_speed
        preset = SPEED_PRESETS[preset_name]
        if preset_name == "fast":
            # "Fast moves immediately."
            return 0.0
        # Logarithmic timing: zero at 0, calibrated to 600 points at the
        # preset rate, growing logarithmically beyond.
        base = CALIBRATION_DISTANCE / preset * 1000.0
        factor = math.log1p(distance / CALIBRATION_DISTANCE) / math.log(2.0)
        return base * factor

    def _target_for_move(
        self, cmd: Command, picture: Optional[Picture]
    ) -> tuple[float, float]:
        ptr = self.platform.pointer()
        if cmd.relative:
            nx, ny = ptr.x + (cmd.x or 0.0), ptr.y + (cmd.y or 0.0)
        else:
            nx, ny = cmd.x or 0.0, cmd.y or 0.0
        if picture is not None and not (
            0 <= nx <= picture.width and 0 <= ny <= picture.height
        ):
            if cmd.relative:
                raise ExecutorError("Mouse move must end within a display.")
            raise ExecutorError(
                "Absolute mouse coordinates must be within the picture. Use + or - in move for relative offsets."
            )
        return nx, ny

    def _exec_move(self, cmd: Command, picture: Optional[Picture]) -> dict:
        pic = picture or self._picture()
        ptr = self.platform.pointer()
        nx, ny = self._target_for_move(cmd, pic)
        distance = math.hypot(nx - ptr.x, ny - ptr.y)
        duration = self._move_duration_ms(distance, cmd.speed)
        self._check_cancelled()
        self.platform.move_to(nx, ny, duration)
        return {"x": nx, "y": ny, "duration_ms": duration, "relative": cmd.relative}

    def _click(self, button: str, count: int) -> None:
        self._check_cancelled()
        # Keep the button tracked if the adapter fails between down and up.
        self.held_buttons.append(button)
        self.platform.click(button, count)
        self.held_buttons.remove(button)

    def _exec_click(self, cmd: Command, picture: Optional[Picture]) -> dict:
        if cmd.button in self.held_buttons:
            raise ExecutorError("Mouse button is already held.")
        pic = picture or self._picture()
        if self.confirmation is not None:
            conf = self.confirmation
            if conf.cancelled:
                self.confirmation = None
                return {"confirmation": "cancelled"}
            if self.clock() < conf.deadline:
                return {"confirmation": "pending", "deadline": conf.deadline}
            self.confirmation = None
            self._check_cancelled()
            self.platform.move_to(conf.x, conf.y, 0.0)
            self._click(cmd.button, cmd.count)
            return {"confirmation": "completed", "x": conf.x, "y": conf.y}
        if cmd.x is not None and cmd.y is not None:
            move = Command("move", x=cmd.x, y=cmd.y, relative=cmd.relative, raw=cmd.raw)
            self._exec_move(move, pic)
        # A plain left click dismisses an annotation under the pointer.
        if cmd.button == "left" and cmd.count == 1 and not cmd.modifiers:
            ptr = self.platform.pointer()
            self._check_cancelled()
            hit = self.drawings.dismiss_at(ptr.x, ptr.y)
            if hit:
                return {
                    "dismissed": [n.id for n in hit],
                    "message": "Dismissed annotation.",
                }
        self._click(cmd.button, cmd.count)
        return {"button": cmd.button, "count": cmd.count}

    def _exec_drag(self, cmd: Command, picture: Optional[Picture]) -> dict:
        pic = picture or self._picture()
        if cmd.button in self.held_buttons:
            raise ExecutorError("Mouse button is already held.")
        start = cmd.points[0]
        self._exec_move(Command("move", x=start[0], y=start[1], raw=cmd.raw), pic)
        self._mouse_down(cmd.button)
        for prev, point in zip(cmd.points, cmd.points[1:]):
            dist = math.hypot(point[0] - prev[0], point[1] - prev[1])
            self._check_cancelled()
            self.platform.move_to(point[0], point[1], self._move_duration_ms(dist, cmd.speed))
        self._mouse_up(cmd.button)
        return {"points": cmd.points, "button": cmd.button}

    def _exec_scroll(self, cmd: Command, picture: Optional[Picture]) -> dict:
        if cmd.scroll_dy or cmd.scroll_dx:
            self.platform.scroll(cmd.scroll_dy, cmd.scroll_dx)
        return {"dy": cmd.scroll_dy, "dx": cmd.scroll_dx}

    # Mouse button holds
    def _mouse_down(self, button: str) -> dict:
        self._check_cancelled()
        if button in self.held_buttons:
            raise ExecutorError("Mouse button is already held.")
        self.held_buttons.append(button)
        self.platform.mouse_down(button)
        return {"button": button, "held": list(self.held_buttons)}

    def _mouse_up(self, button: str) -> dict:
        self.platform.mouse_up(button)
        self.held_buttons.remove(button)
        return {"button": button, "held": list(self.held_buttons)}

    def _exec_down(self, cmd: Command, picture: Optional[Picture]) -> dict:
        return self._mouse_down(cmd.button)

    def _exec_up(self, cmd: Command, picture: Optional[Picture]) -> dict:
        if cmd.button not in self.held_buttons:
            raise ExecutorError("Mouse button is not held.")
        if cmd.x is not None and cmd.y is not None:
            # `up X,Y` lifts the mouse at a point (ink / stroke endpoint).
            pic = picture or self._picture()
            self._exec_move(Command("move", x=cmd.x, y=cmd.y), pic)
        return self._mouse_up(cmd.button)

    # Keyboard
    def _validate_chord(self, cmd: Command) -> None:
        caps = getattr(self.platform, "capabilities", None)
        held = set(self.held_keys + self.held_modifiers)
        for name in [*cmd.modifiers, cmd.key]:
            if caps and (caps.key_names or caps.name != "memory") and name.lower() not in caps.key_names:
                raise ExecutorError(
                    f"{name} is unavailable in the current keyboard layout. Use text for literal text."
                )
            if name in held or (name in cmd.modifiers and name in self.held_buttons):
                raise ExecutorError(f"{name} is already held. Use release before tapping it.")
            held.add(name)

    def _exec_press(self, cmd: Command, picture: Optional[Picture]) -> dict:
        self._validate_chord(cmd)
        key = cmd.key
        mods = list(cmd.modifiers)
        # An input helper can fail after sending the key-down event.
        for name in [*mods, key]:
            self._check_cancelled()
            self.held_keys.append(name)
            self.platform.key_down(name)
        if cmd.duration_ms:
            self._check_cancelled()
            self.platform.sleep_ms(cmd.duration_ms)
        for name in [key, *reversed(mods)]:
            self.platform.key_up(name)
            self.held_keys.remove(name)
        return {"key": key, "modifiers": mods, "duration_ms": cmd.duration_ms}

    def _exec_hold(self, cmd: Command, picture: Optional[Picture]) -> dict:
        if cmd.action == "mouse":
            return self._mouse_down(cmd.button)
        self._validate_chord(cmd)
        key = cmd.key
        mods = list(cmd.modifiers)
        for name in mods:
            self._check_cancelled()
            self.held_modifiers.append(name)
            self.platform.key_down(name)
        self._check_cancelled()
        if mods:
            self.held_keys.append(key)
        else:
            # Bare modifiers live in held_modifiers so release clears them.
            if key.lower() in (
                "command",
                "shift",
                "option",
                "ctrl",
                "control",
                "right_shift",
                "right_option",
                "right_ctrl",
                "right_cmd",
                "right_command",
            ):
                self.held_modifiers.append(key)
            else:
                self.held_keys.append(key)
        self.platform.key_down(key)
        return {
            "key": key,
            "modifiers": mods,
            "held": self.held_keys + self.held_modifiers,
        }

    def _exec_text(self, cmd: Command, picture: Optional[Picture]) -> dict:
        if self.any_held:
            raise ExecutorError(
                "Use release before text when any keys or modifiers are held."
            )
        if len(cmd.text.encode("utf-8")) > 8192:
            raise ExecutorError("Oversized text command.")
        if not getattr(
            getattr(self.platform, "capabilities", None), "can_key_text", True
        ):
            raise ExecutorError("Text input is unavailable on this platform.")
        self.platform.type_text(cmd.text)
        return {"text": cmd.text}

    def _exec_hotkey(self, cmd: Command, picture: Optional[Picture]) -> dict:
        if not self.symbolic_hotkeys_enabled:
            raise ExecutorError("Symbolic hotkeys are disabled on this platform.")
        if self.any_held:
            raise ExecutorError(
                "Use release before a symbolic hotkey when keys or mouse buttons are held."
            )
        self.platform.symbolic_hotkey(cmd.key)
        return {"symbolic_hotkey": cmd.key}

    def _exec_release(self, cmd: Command, picture: Optional[Picture]) -> dict:
        held = self.any_held
        self.release_all()
        return {"released": held}

    # Timing and confirmation
    def _exec_sleep(self, cmd: Command, picture: Optional[Picture]) -> dict:
        if cmd.raw.strip().lower() == "sleep":
            return {"duration_ms": 0.0, "noop": True}
        self.platform.sleep_ms(cmd.duration_ms)
        return {"duration_ms": cmd.duration_ms}

    def _exec_wait(self, cmd: Command, picture: Optional[Picture]) -> dict:
        now = self.clock()
        remaining = cmd.timestamp - now
        if remaining > 0:
            self.platform.sleep_ms(remaining * 1000.0)
        return {"timestamp": cmd.timestamp, "waited_ms": max(0.0, remaining * 1000.0)}

    def _exec_confirm(self, cmd: Command, picture: Optional[Picture]) -> dict:
        if cmd.cancel:
            if self.confirmation is not None:
                self.confirmation.cancelled = True
                self.confirmation = None
            return {"cancelled": True}
        if not self.local_mac:
            raise ExecutorError("The confirm command requires the local Mac.")
        if self.any_held:
            raise ExecutorError("Use release before confirm.")
        now = self.clock()
        self.confirmation = Confirmation(
            duration_ms=cmd.duration_ms,
            x=cmd.x or 0.0,
            y=cmd.y or 0.0,
            started_at=now,
            deadline=now + cmd.duration_ms / 1000.0,
        )
        return {"x": cmd.x, "y": cmd.y, "duration_ms": cmd.duration_ms}

    # Screenshots
    def _take_screenshot(self, region=None, to_clipboard: bool = False) -> dict:
        copy = getattr(self.platform, "set_clipboard_image", None)
        if to_clipboard and not callable(copy):
            raise ExecutorError("Image clipboard is unavailable on this platform.")
        pic = self._require_picture()
        if region is not None:
            x, y, right, bottom = region
            if not (0 <= x < right <= pic.width and 0 <= y < bottom <= pic.height):
                raise ExecutorError("Invalid screenshot region.")
            pic = Picture(right - x, bottom - y)
        simulated = self.platform.name == "memory" and not self.allow_capture
        self._check_cancelled()
        if simulated:
            shot = Screenshot(pic, display_id="main", source="memory")
        elif region is None:
            shot = self.platform.screenshot()
        else:
            crop = getattr(self.platform, "screenshot_region", None)
            if not callable(crop):
                raise ExecutorError("Region capture is unavailable on this platform.")
            shot = crop((x, y, pic.width, pic.height))
        if not simulated:
            shot.require_png()
            if shot.picture != pic:
                raise ExecutorError("Capture dimensions do not match the requested picture.")
        if to_clipboard and callable(copy):
            self._check_cancelled()
            copy(shot)
        self.screenshots.append(shot)
        self.screenshot_counter += 1
        detail = {
            "index": self.screenshot_counter,
            "bytes": len(shot.png),
            "display_id": shot.display_id,
            "simulated": simulated,
        }
        if region is not None:
            detail["region"] = region
        if to_clipboard:
            detail["to_clipboard"] = True
        return detail

    def _exec_screenshot(self, cmd: Command, picture: Optional[Picture]) -> dict:
        return self._take_screenshot()

    def _exec_screenshotToClipboard(
        self, cmd: Command, picture: Optional[Picture]
    ) -> dict:
        return self._take_screenshot(to_clipboard=True)

    def _exec_screenshotRegion(self, cmd: Command, picture: Optional[Picture]) -> dict:
        region = (
            cmd.points[0][0],
            cmd.points[0][1],
            cmd.points[1][0],
            cmd.points[1][1],
        )
        return self._take_screenshot(region=region)

    def _exec_screenshotRegionToClipboard(
        self, cmd: Command, picture: Optional[Picture]
    ) -> dict:
        region = (
            cmd.points[0][0],
            cmd.points[0][1],
            cmd.points[1][0],
            cmd.points[1][1],
        )
        return self._take_screenshot(region=region, to_clipboard=True)

    # Drawings and ink
    def _drawing_canvas(self, cmd: Command) -> str:
        # Command has no canvas field; canvas_id could be carried in detail.
        return getattr(cmd, "canvas_id", "") or "desktop"

    def _exec_clearAnnotations(self, cmd: Command, picture: Optional[Picture]) -> dict:
        self.drawings.clear()
        return {
            "message": "User cleared desktop shapes, labels and ink. Tools reset. Start with absolute coordinates."
        }

    def _exec_canvasList(self, cmd: Command, picture: Optional[Picture]) -> dict:
        return {"canvases": self.drawings.canvas_list()}

    def _exec_platter(self, cmd, picture):
        pic = self._require_picture()
        node = self._apply_drawing(cmd, pic)
        return {"id": node.id if node else ""}

    _exec_rect = _exec_platter
    _exec_line = _exec_platter
    _exec_polyline = _exec_platter
    _exec_circle = _exec_platter
    _exec_arc = _exec_platter
    _exec_label = _exec_platter

    def _apply_drawing(self, cmd: Command, picture: Picture):
        if (
            self.drawings.picture.width != picture.width
            or self.drawings.picture.height != picture.height
        ):
            self.drawings.picture = picture
        return self.drawings.apply_command(cmd, self._drawing_canvas(cmd))

    def _exec_ink(self, cmd: Command, picture: Optional[Picture]) -> dict:
        pic = self._require_picture()
        if (
            self.drawings.picture.width != pic.width
            or self.drawings.picture.height != pic.height
        ):
            self.drawings.picture = pic
        state = self.drawings.apply_ink(cmd, self._drawing_canvas(cmd))
        return {"strokes": len(state.strokes), "tool": state.active_tool}

    # Tasks and session control

    def _exec_task(self, cmd: Command, picture: Optional[Picture]) -> dict:
        if self.store is None:
            raise ExecutorError("Task commands require a session store.")
        task_id = cmd.task_id.removeprefix("task")
        if not task_id.isdecimal():
            raise ExecutorError("A numeric task ID is required.")
        if cmd.action == "activate":
            task = self.store.activate_task(int(task_id))
        elif cmd.action == "dismiss":
            task = self.store.dismiss_task(int(task_id), cmd.reason)
        elif cmd.action == "finish":
            task = self.store.finish_task(int(task_id), cmd.reason)
        else:
            raise ExecutorError("Unknown task action.")
        return {"action": cmd.action, "task_id": cmd.task_id, "state": task.state,
                "hidden": task.hidden, "reason": task.reason}

    def _exec_hangup(self, cmd: Command, picture: Optional[Picture]) -> dict:
        self.stopped = True
        self.confirmation = None
        self.release_all()
        return {"stopped": True}

    def _exec_inspect(self, cmd: Command, picture: Optional[Picture]) -> dict:
        ptr = self.platform.pointer()
        return {
            "pointer": {"x": ptr.x, "y": ptr.y},
            "held_keys": list(self.held_keys),
            "held_modifiers": list(self.held_modifiers),
            "held_buttons": list(self.held_buttons),
            "drawings": len(self.drawings.nodes),
        }


def platform_picture(platform: Platform) -> Picture:
    try:
        return platform.picture()
    except Exception:
        return Picture(0.0, 0.0)
