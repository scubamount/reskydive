"""Platform abstraction: everything a desktop executor needs from the OS."""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field
from typing import Protocol

from ..geometry import Picture

_PNG_BLOCK_BYTES = 1 << 20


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


def capture_rect(display: DisplayInfo, region) -> tuple[int, int, int, int]:
    """Convert a picture-local rectangle to integer desktop points."""
    if not isinstance(region, (tuple, list)) or len(region) != 4 or not all(
        type(v) is int or isinstance(v, float) and v.is_integer() for v in region
    ):
        raise ValueError("Screenshot region needs four integer points")
    x, y, w, h = map(int, region)
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > display.width or y + h > display.height:
        raise ValueError("Screenshot region is outside the display or empty")
    return int(display.x) + x, int(display.y) + y, w, h


def _check_indexed_row(row: bytearray, previous: bytearray, width: int, depth: int, entries: int) -> None:
    # PNG filters operate on packed bytes, not on individual palette indexes.
    mode = row[0]
    if mode:
        for i in range(1, len(row)):
            left = row[i - 1] if i > 1 else 0
            above = previous[i] if previous else 0
            if mode == 1:
                predictor = left
            elif mode == 2:
                predictor = above
            elif mode == 3:
                predictor = (left + above) // 2
            else:  # Paeth breaks ties in left, above, upper-left order.
                corner = previous[i - 1] if previous and i > 1 else 0
                estimate = left + above - corner
                predictor = min((left, above, corner), key=lambda v: abs(estimate - v))
            row[i] = (row[i] + predictor) & 255
    if depth == 8:
        invalid = max(row[1:]) >= entries
    else:
        mask = (1 << depth) - 1
        invalid = any(((row[1 + bit // 8] >> (8 - depth - bit % 8)) & mask) >= entries
                      for bit in range(0, width * depth, depth))
    if invalid:
        raise ValueError("Invalid PNG palette index")


def checked_png(png: bytes, width: int, height: int) -> bytes:
    if not png.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR") or len(png) < 45:
        raise ValueError("Invalid PNG screenshot")
    if min(width, height) < 1 or struct.unpack_from(">II", png, 16) != (width, height):
        raise ValueError("Unexpected screenshot dimensions")
    depth, color, compression, filtering, interlaced = png[24:29]
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color)
    if (not channels or compression or filtering or interlaced
            or depth not in (1, 2, 4, 8, 16) or (depth < 8 and color not in (0, 3))
            or (color == 3 and depth == 16)):
        raise ValueError("Unsupported PNG screenshot format")
    stride = 1 + (width * channels * depth + 7) // 8
    if color == 3 and stride - 1 > _PNG_BLOCK_BYTES:
        raise ValueError("Indexed PNG row exceeds 1 MiB")
    stream = zlib.decompressobj()
    decoded = 0
    palette = 0
    pixels = pixels_ended = False
    pending = bytearray()
    previous = bytearray()
    offset = 8
    while offset + 12 <= len(png):
        size, kind = struct.unpack_from(">I4s", png, offset)
        end = offset + 8 + size
        if end + 4 > len(png) or zlib.crc32(png[offset + 4:end]) != int.from_bytes(png[end:end + 4]):
            raise ValueError("Corrupt PNG screenshot")
        if not kind.isalpha() or not kind[2:3].isupper():
            raise ValueError("Invalid PNG chunk type")
        if pixels and kind != b"IDAT":
            pixels_ended = True
        if kind == b"IHDR":
            if offset != 8:
                raise ValueError("Duplicate PNG header")
        elif kind == b"PLTE":
            max_entries = 1 << depth if color == 3 else 256
            if palette or pixels or color in (0, 4) or not 0 < size <= 3 * max_entries or size % 3:
                raise ValueError("Invalid PNG palette")
            palette = size // 3
        elif kind == b"IDAT":
            if pixels_ended or (color == 3 and not palette):
                raise ValueError("Invalid PNG chunk order")
            pixels = True
            data = png[offset + 8:end]
            while data:
                try:
                    block = stream.decompress(data, _PNG_BLOCK_BYTES)
                except zlib.error:
                    raise ValueError("Corrupt PNG pixel data") from None
                if any(value > 4 for value in block[-decoded % stride::stride]):
                    raise ValueError("Invalid PNG scanline filter")
                decoded += len(block)
                if decoded > height * stride or stream.unused_data:
                    raise ValueError("Excess PNG pixel data")
                if color == 3 and palette < 1 << depth:
                    # A row can span both IDAT chunks and decompressor blocks.
                    pending.extend(block)
                    complete = len(pending) - len(pending) % stride
                    for start in range(0, complete, stride):
                        row = pending[start:start + stride]
                        _check_indexed_row(row, previous, width, depth, palette)
                        previous = row
                    del pending[:complete]
                data = stream.unconsumed_tail
        elif kind == b"IEND":
            if not size and end + 4 == len(png) and stream.eof and decoded == height * stride:
                return png
            break
        elif kind[:1].isupper():
            raise ValueError("Unknown critical PNG chunk")
        offset = end + 4
    raise ValueError("Incomplete PNG screenshot")


@dataclass
class Screenshot:
    """A screen picture: PNG bytes plus its size in points."""

    picture: Picture
    png: bytes = b""
    display_id: str = ""
    source: str = ""

    def require_png(self) -> None:
        # Backing pixels can differ from the picture size in points.
        if len(self.png) < 24:
            raise ValueError("Invalid PNG screenshot")
        checked_png(self.png, *struct.unpack_from(">II", self.png, 16))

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
    """In-memory platform used for tests and offline demos.

    It records every action in `events` and keeps a virtual pointer, hold
    state and clipboard. `width`/`height` define its single display.
    """

    name: str = "memory"
    width: float = 1920.0
    height: float = 1080.0
    dry_run: bool = False
    capabilities: PlatformCapabilities = field(
        default_factory=lambda: PlatformCapabilities(name="memory", screenshots=False)
    )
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
