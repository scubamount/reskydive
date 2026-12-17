"""Platform abstraction: everything a desktop executor needs from the OS."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Protocol

from ..geometry import Picture


class PlatformError(RuntimeError):
    """A platform backend could not perform an input or capture action."""


@dataclass
class DisplayInfo:
    """A capturable display in desktop points."""

    id: str
    x: float
    y: float
    width: float
    height: float
    primary: bool = False
    name: str = ""

    def picture(self) -> Picture:
        return Picture(self.width, self.height)


@dataclass
class Screenshot:
    """A screen picture: PNG bytes plus its size in points."""

    picture: Picture
    png: bytes = b""
    display_id: str = ""
    source: str = ""

    def as_base64(self) -> str:
        import base64

        return base64.b64encode(self.png).decode("ascii") if self.png else ""


@dataclass
class PointerState:
    x: float
    y: float
    display_id: str = ""


@dataclass
class PlatformCapabilities:
    """What the current platform supports (drives executor validation)."""

    name: str = "memory"
    symbolic_hotkeys: bool = True
    confirm: bool = True
    local_mac: bool = True
    ink: bool = True
    drawings: bool = True
    screenshots: bool = True
    key_names: tuple[str, ...] = ()
    can_key_text: bool = True  # False for keycode-only remote targets


class Platform(Protocol):
    """Desktop control backend."""

    name: str
    capabilities: PlatformCapabilities

    def displays(self) -> list[DisplayInfo]: ...

    def picture(self, display_id: str = "") -> Picture: ...

    def screenshot(self, display_id: str = "") -> Screenshot: ...

    def pointer(self) -> PointerState: ...

    def move_to(self, x: float, y: float, duration_ms: float = 0.0) -> None: ...

    def click(self, button: str = "left", count: int = 1) -> None: ...

    def mouse_down(self, button: str = "left") -> None: ...

    def mouse_up(self, button: str = "left") -> None: ...

    def scroll(self, dy: int, dx: int = 0) -> None: ...

    def key_down(self, key: str, modifiers: list[str] | None = None) -> None: ...

    def key_up(self, key: str, modifiers: list[str] | None = None) -> None: ...

    def type_text(self, text: str) -> None: ...

    def symbolic_hotkey(self, name: str) -> None: ...

    def set_clipboard(self, text: str) -> None: ...

    def sleep_ms(self, ms: float) -> None: ...


@dataclass
class MemoryPlatform:
    """In-memory platform used for tests, WSL fallbacks and offline demos.

    It records every action in `events` and keeps a virtual pointer, hold
    state and clipboard. `width`/`height` define its single display.
    """

    name: str = "memory"
    width: float = 1920.0
    height: float = 1080.0
    dry_run: bool = False
    capabilities: PlatformCapabilities = field(default_factory=lambda: PlatformCapabilities(name="memory"))
    events: list[tuple] = field(default_factory=list)
    _x: float = 0.0
    _y: float = 0.0
    _buttons: set[str] = field(default_factory=set)
    _keys: set[str] = field(default_factory=set)
    clipboard: str = ""

    def displays(self) -> list[DisplayInfo]:
        return [DisplayInfo(id="main", x=0, y=0, width=self.width, height=self.height, primary=True, name="Memory Display")]

    def picture(self, display_id: str = "") -> Picture:
        return Picture(self.width, self.height)

    def screenshot(self, display_id: str = "") -> Screenshot:
        return Screenshot(picture=self.picture(display_id), png=b"", display_id=display_id or "main")

    def pointer(self) -> PointerState:
        return PointerState(self._x, self._y, "main")

    def move_to(self, x: float, y: float, duration_ms: float = 0.0) -> None:
        self._x, self._y = x, y
        self.events.append(("move", x, y, duration_ms))

    def click(self, button: str = "left", count: int = 1) -> None:
        self.events.append(("click", button, count, self._x, self._y))

    def mouse_down(self, button: str = "left") -> None:
        self._buttons.add(button)
        self.events.append(("mouse_down", button, self._x, self._y))

    def mouse_up(self, button: str = "left") -> None:
        self._buttons.discard(button)
        self.events.append(("mouse_up", button, self._x, self._y))

    def scroll(self, dy: int, dx: int = 0) -> None:
        self.events.append(("scroll", dy, dx))

    def key_down(self, key: str, modifiers: list[str] | None = None) -> None:
        self._keys.add(key)
        self.events.append(("key_down", key, tuple(modifiers or [])))

    def key_up(self, key: str, modifiers: list[str] | None = None) -> None:
        self._keys.discard(key)
        self.events.append(("key_up", key, tuple(modifiers or [])))

    def type_text(self, text: str) -> None:
        self.events.append(("type_text", text))

    def symbolic_hotkey(self, name: str) -> None:
        self.events.append(("symbolic_hotkey", name))

    def set_clipboard(self, text: str) -> None:
        self.clipboard = text
        self.events.append(("clipboard", text))

    def sleep_ms(self, ms: float) -> None:
        self.events.append(("sleep", ms))
