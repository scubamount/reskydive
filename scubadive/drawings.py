"""Glass drawings and ink layers (annotations).

Mirrors the original DesktopControl drawing model: each drawing is a node with a
kind (platter, rect, line, polyline, circle, arc, label), geometry in picture
points, styling, and an optional unique id. Drawings live on the desktop or on
an attached canvas window (at most 32 canvases). Ink strokes are kept as a
separate layer per canvas and can be edited with selection copy/cut/paste.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from .commands import Command
from .geometry import Picture

MAX_CANVASES = 32


@dataclass
class DrawingNode:
    kind: str  # platter | rect | line | polyline | circle | arc | label
    id: str = ""
    canvas_id: str = "desktop"
    points: list[tuple[float, float]] = field(default_factory=list)
    color: Optional[str] = None
    fill: Optional[str] = None
    stroke: Optional[str] = None
    tint: Optional[str] = None
    width: Optional[float] = None
    radius: Optional[float] = None
    cx: Optional[float] = None
    cy: Optional[float] = None
    start_angle: Optional[float] = None
    sweep: Optional[float] = None
    text: str = ""
    font_size: Optional[float] = None
    font_name: str = ""
    text_style: str = "body"
    emphasized: bool = False
    picture_size: tuple[float, float] = (0.0, 0.0)

    def bounding_box(self) -> tuple[float, float, float, float]:
        """(x0, y0, x1, y1) in picture points (approximate for circles/labels)."""
        if self.kind in ("circle", "arc"):
            cx, cy, r = self.cx or 0.0, self.cy or 0.0, self.radius or 0.0
            return (cx - r, cy - r, cx + r, cy + r)
        if self.kind == "label":
            x = self.points[0][0] if self.points else 0.0
            y = self.points[0][1] if self.points else 0.0
            size = self.font_size or 16.0
            return (x, y, x + size * max(1, len(self.text)), y + size * 1.4)
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        if not xs:
            return (0.0, 0.0, 0.0, 0.0)
        return (min(xs), min(ys), max(xs), max(ys))

    def contains(self, x: float, y: float) -> bool:
        x0, y0, x1, y1 = self.bounding_box()
        return x0 <= x <= x1 and y0 <= y <= y1

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "kind": self.kind,
            "id": self.id,
            "canvas_id": self.canvas_id,
            "points": self.points,
            "picture_size": self.picture_size,
        }
        if self.color:
            d["color"] = self.color
        if self.fill:
            d["fill"] = self.fill
        if self.stroke:
            d["stroke"] = self.stroke
        if self.tint:
            d["tint"] = self.tint
        if self.width is not None:
            d["width"] = self.width
        if self.radius is not None:
            d["radius"] = self.radius
        if self.kind in ("circle", "arc"):
            d["center"] = (self.cx, self.cy)
        if self.kind == "arc":
            d["start_angle"] = self.start_angle
            d["sweep"] = self.sweep
        if self.kind == "label":
            d["text"] = self.text
            d["text_style"] = self.text_style
            d["font_name"] = self.font_name
            d["emphasized"] = self.emphasized
            if self.font_size is not None:
                d["font_size"] = self.font_size
        return d


@dataclass
class Canvas:
    id: str
    owner: str = ""
    is_open: bool = True
    window: int = 0


@dataclass
class InkStroke:
    tool: str
    points: list[tuple[float, float]]
    color: Optional[str] = None
    size: Optional[float] = None
    text: str = ""
    background: bool = False
    canvas_id: str = "desktop"


@dataclass
class InkState:
    """Per-canvas ink tool state (mirrors DesktopControl ink overlay)."""

    active_tool: Optional[str] = None
    tool_down: bool = False
    current: Optional[InkStroke] = None
    strokes: list[InkStroke] = field(default_factory=list)
    selection: list[InkStroke] = field(default_factory=list)
    clipboard: list[InkStroke] = field(default_factory=list)
    text_background: bool = False
    bg_color: Optional[str] = None
    bg_size: Optional[float] = None
    color: Optional[str] = None
    size: Optional[float] = None

    def reset(self) -> None:
        self.active_tool = None
        self.tool_down = False
        self.current = None
        self.strokes.clear()
        self.selection.clear()
        self.text_background = False
        self.bg_color = None
        self.bg_size = None
        self.color = None
        self.size = None


class DrawingError(ValueError):
    """Raised when a drawing command cannot be applied."""


class DrawingStore:
    """Tracks drawings, canvases and ink for the desktop and attached canvases."""

    def __init__(self, picture: Optional[Picture] = None):
        self.picture = picture or Picture(0, 0)
        self.nodes: list[DrawingNode] = []
        self.canvases: list[Canvas] = []
        self.ink: dict[str, InkState] = {"desktop": InkState()}
        self._next_id = 1

    # Canvases
    def add_canvas(self, canvas_id: str, owner: str = "", window: int = 0) -> Canvas:
        if len(self.canvases) >= MAX_CANVASES:
            raise DrawingError("Canvas list exceeds 32 entries.")
        if any(c.id == canvas_id for c in self.canvases):
            return next(c for c in self.canvases if c.id == canvas_id)
        canvas = Canvas(id=canvas_id, owner=owner, window=window)
        self.canvases.append(canvas)
        self.ink.setdefault(canvas_id, InkState())
        return canvas

    def close_canvas(self, canvas_id: str) -> None:
        for c in self.canvases:
            if c.id == canvas_id:
                c.is_open = False
                break

    def canvas_list(self) -> list[dict[str, Any]]:
        return [
            {
                "id": c.id,
                "window": c.window,
                "isOpen": c.is_open,
                "owner": c.owner,
                "drawing": self._canvas_drawing_count(c.id),
            }
            for c in self.canvases
        ]

    def _canvas_drawing_count(self, canvas_id: str) -> int:
        return sum(1 for n in self.nodes if n.canvas_id == canvas_id)

    # Drawing nodes
    def _fresh_id(self, prefix: str) -> str:
        while True:
            candidate = f"{prefix}-{self._next_id}"
            self._next_id += 1
            if not any(n.id == candidate for n in self.nodes):
                return candidate

    def apply_command(
        self, cmd: Command, canvas_id: str = "desktop"
    ) -> Optional[DrawingNode]:
        """Apply one drawing command and return the created/updated node."""
        if canvas_id not in self.ink:
            raise DrawingError(f"Unknown canvas {canvas_id!r}.")
        name = cmd.name
        if name == "clearAnnotations":
            self.clear(canvas_id)
            return None
        if name == "canvasList":
            return None
        if name in ("platter", "rect", "line", "polyline", "circle", "arc", "label"):
            return self._apply_node(cmd, canvas_id)
        raise DrawingError(f"Unsupported drawing command {name!r}.")

    def _apply_node(self, cmd: Command, canvas_id: str) -> DrawingNode:
        if cmd.id:
            existing = [n for n in self.nodes if n.id == cmd.id]
            if existing:
                if any(n.canvas_id != canvas_id for n in existing):
                    raise DrawingError(
                        f"{cmd.id} exists on both the desktop and a canvas. Use unique drawing IDs."
                    )
                self.nodes.remove(existing[0])
        node = DrawingNode(
            kind=cmd.name,
            id=cmd.id or self._fresh_id(cmd.name),
            canvas_id=canvas_id,
            points=list(cmd.points),
            color=cmd.color,
            fill=cmd.fill,
            stroke=cmd.stroke,
            tint=cmd.tint,
            width=cmd.width,
            radius=cmd.radius,
            cx=cmd.cx,
            cy=cmd.cy,
            start_angle=cmd.start_angle,
            sweep=(
                (cmd.end_angle - cmd.start_angle)
                if cmd.start_angle is not None and cmd.end_angle is not None
                else None
            ),
            text=cmd.label_text,
            font_size=cmd.width if cmd.name == "label" else None,
            font_name=cmd.font,
            text_style=cmd.style or "body",
            emphasized=cmd.emphasized,
            picture_size=(self.picture.width, self.picture.height),
        )
        if cmd.name == "label":
            node.points = [(cmd.x or 0.0, cmd.y or 0.0)]
        self.nodes.append(node)
        return node

    def clear(self, canvas_id: Optional[str] = None) -> None:
        if canvas_id is None:
            self.nodes.clear()
            for state in self.ink.values():
                state.reset()
        else:
            self.nodes = [n for n in self.nodes if n.canvas_id != canvas_id]
            if canvas_id in self.ink:
                self.ink[canvas_id].reset()

    def dismiss_at(
        self, x: float, y: float, canvas_id: str = "desktop"
    ) -> list[DrawingNode]:
        """A plain left click dismisses the annotation under the point."""
        hit = [n for n in self.nodes if n.canvas_id == canvas_id and n.contains(x, y)]
        for n in hit:
            self.nodes.remove(n)
        return hit

    def find(self, drawing_id: str) -> Optional[DrawingNode]:
        return next((n for n in self.nodes if n.id == drawing_id), None)

    # Ink
    def apply_ink(self, cmd: Command, canvas_id: str = "desktop") -> InkState:
        state = self.ink.setdefault(canvas_id, InkState())
        tool = cmd.tool
        action = cmd.action
        points = list(cmd.ink_points)
        if cmd.ink_color:
            state.color = cmd.ink_color
        if cmd.ink_size is not None:
            state.size = cmd.ink_size
        if tool == "text1":
            stroke = InkStroke(
                tool="text1",
                points=points,
                color=state.color,
                size=state.size,
                text=cmd.ink_text,
                canvas_id=canvas_id,
            )
            state.strokes.append(stroke)
            state.active_tool = "text1"
            return state
        if tool == "bg":
            if action == "on":
                state.text_background = True
                state.bg_color = cmd.ink_color or state.color
            elif action == "off":
                state.text_background = False
            elif action == "down":
                state.bg_color = cmd.ink_color or state.color
                state.bg_size = cmd.ink_size or state.size
                if state.bg_color is None:
                    raise DrawingError(
                        "Use bg on [COLOR] or bg off for text backgrounds. Marker actions are move, down and up."
                    )
                state.tool_down = True
                state.current = InkStroke(
                    "bg",
                    points,
                    state.bg_color,
                    state.bg_size,
                    background=True,
                    canvas_id=canvas_id,
                )
            elif action == "up":
                if state.current is not None:
                    state.current.points.extend(points)
                    state.strokes.append(state.current)
                    state.current = None
                state.tool_down = False
            elif action == "move":
                if not points:
                    raise DrawingError(
                        "Use bg move [@SPEED] X,Y. Set color and width with bg down."
                    )
                if state.tool_down and state.current is not None:
                    state.current.points.extend(points)
            return state
        if tool == "selection":
            if action == "copy":
                if not state.selection:
                    raise DrawingError("Select ink before copying or cutting.")
                state.clipboard = list(state.selection)
            elif action == "cut":
                if not state.selection:
                    raise DrawingError("Select ink before copying or cutting.")
                state.clipboard = list(state.selection)
                for s in state.selection:
                    if s in state.strokes:
                        state.strokes.remove(s)
                state.selection.clear()
            elif action == "paste":
                if not state.clipboard:
                    raise DrawingError(
                        "Copy or cut ink on this display before pasting."
                    )
                for s in state.clipboard:
                    self.strokes_append(state, s, points)
            elif action in ("", "down", "up", "move"):
                if action == "up" and state.current is not None:
                    if points:
                        state.current.points.extend(points)
                    state.selection.append(state.current)
                    state.current = None
                    state.tool_down = False
                elif points:
                    state.current = InkStroke("selection", points, canvas_id=canvas_id)
                    state.tool_down = action == "down"
            return state
        # Pens and eraser
        if tool == "eraser":
            if action == "move" and not points:
                raise DrawingError("Start with an absolute point.")
            if points:
                for s in list(state.strokes):
                    if any(self._near(s, p) for p in points):
                        state.strokes.remove(s)
            return state
        # pen2..pen7

        if action in ("move", "down", "up", "", None):
            if action == "down" or (
                action in ("", None) and points and not state.tool_down
            ):
                if state.current is not None:
                    raise DrawingError(
                        "Finish the current stroke before starting another."
                    )
                state.active_tool = tool
                state.color = cmd.ink_color or state.color
                state.size = cmd.ink_size or state.size
                if not points:
                    raise DrawingError("Start with an absolute point.")
                state.current = InkStroke(
                    tool, list(points), state.color, state.size, canvas_id=canvas_id
                )
                state.tool_down = True
            elif action == "move":
                if state.current is None:
                    if not points:
                        raise DrawingError("Start with an absolute point.")
                    state.current = InkStroke(
                        tool,
                        list(points),
                        cmd.ink_color or state.color,
                        cmd.ink_size or state.size,
                        canvas_id=canvas_id,
                    )
                    state.tool_down = True
                else:
                    state.current.points.extend(points)
            elif action == "up":
                if state.current is not None:
                    state.current.points.extend(points)
                    state.strokes.append(state.current)
                    state.current = None
                state.tool_down = False
            return state
        raise DrawingError(f"Unknown ink command {action!r}.")

    @staticmethod
    def strokes_append(
        state: InkState, stroke: InkStroke, offset: list[tuple[float, float]]
    ) -> None:
        dx, dy = offset[0] if offset else (0.0, 0.0)
        moved = InkStroke(
            tool=stroke.tool,
            points=[(x + dx, y + dy) for x, y in stroke.points],
            color=stroke.color,
            size=stroke.size,
            text=stroke.text,
            background=stroke.background,
            canvas_id=stroke.canvas_id,
        )
        state.strokes.append(moved)

    @staticmethod
    def _near(
        stroke: InkStroke, point: tuple[float, float], radius: float = 8.0
    ) -> bool:
        px, py = point
        return any(
            abs(x - px) <= radius and abs(y - py) <= radius for x, y in stroke.points
        )

    def ink_stats(self) -> dict[str, Any]:
        return {
            "canvases": {
                cid: {"strokes": len(s.strokes), "tool": s.active_tool}
                for cid, s in self.ink.items()
            },
            "node_count": len(self.nodes),
        }
