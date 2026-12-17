"""The Scubadive session loop: model -> commands -> executor -> picture -> model.

A Session holds a ChatModel, a Platform, a DesktopExecutor, a Config and a
TaskStore. `send(text)` appends the user message, asks the model for a reply,
parses it as desktop commands, executes them, and records the results and the
next picture for future turns. Events are emitted through a callback for the
wire protocol / UI.
"""

from __future__ import annotations

import base64
import time
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Optional

from .commands import Command, parse_reply
from .config import Config, ModelSpec
from .drawings import DrawingStore
from .executor import CommandResult, DesktopExecutor, platform_picture
from .geometry import Picture
from .models import ChatMessage, ChatModel, ModelRegistry, ModelError
from .platforms import detect_platform, get_platform
from .prompts import build_system_prompt
from .store import TaskStore


@dataclass
class SessionEvent:
    type: str
    payload: dict[str, Any] = field(default_factory=dict)
    at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, **self.payload, "at": self.at}


class SessionError(Exception):
    pass


class Session:
    """One desktop-control conversation."""

    def __init__(
        self,
        model: ChatModel | ModelSpec | str | None = None,
        *,
        config: Optional[Config] = None,
        platform: Any = None,
        executor: Optional[DesktopExecutor] = None,
        store: Optional[TaskStore] = None,
        registry: Optional[ModelRegistry] = None,
        on_event: Optional[Callable[[SessionEvent], None]] = None,
        platform_name: Optional[str] = None,
        system_prompt_extra: str = "",
    ):
        self.config = config or Config.default()
        self.platform = platform or get_platform(
            platform_name or self.config.platform or detect_platform()
        )
        self.drawings = DrawingStore(platform_picture(self.platform))
        self.executor = executor or DesktopExecutor(self.platform, self.drawings)
        self.store = store or TaskStore(":memory:")
        self.on_event = on_event
        self.events: list[SessionEvent] = []
        self.history: list[ChatMessage] = []
        self.turn_index = 0
        self.stopped = False
        self.system_prompt_extra = system_prompt_extra

        if isinstance(model, ChatModel) or (
            model is not None and hasattr(model, "complete")
        ):
            self.model = model
        else:
            if registry is None:
                registry = ModelRegistry(self.config.models)
            if model is None:
                spec = self.config.model()
                registry.register(spec)
                model_id = spec.id
            elif isinstance(model, ModelSpec):
                registry.register(model)
                model_id = model.id
            else:
                model_id = model
                if model_id not in {m.id for m in registry.specs()}:
                    registry.register(self.config.model(model_id))
            self.model = registry.get(model_id)
        self._system_prompt: Optional[str] = None

    # Events
    def _emit(self, event_type: str, **payload: Any) -> SessionEvent:
        ev = SessionEvent(type=event_type, payload=payload)
        self.events.append(ev)
        if self.on_event:
            try:
                self.on_event(ev)
            except Exception:
                pass
        return ev

    # Prompts
    def picture(self) -> Picture:
        try:
            return self.platform.picture()
        except Exception:
            return Picture(0.0, 0.0)

    def system_prompt(self) -> str:
        if self._system_prompt is None:
            pic = self.picture()
            notes: dict[str, str] = {}
            for note in self.store.list_notes(0):
                contents = self.store.get_note(0, note["path"])
                if contents:
                    notes[note["path"]] = contents
            self._system_prompt = build_system_prompt(
                platform_name=self.platform.capabilities.name,
                picture_width=pic.width,
                picture_height=pic.height,
                extra=self.system_prompt_extra,
                notes=notes or None,
            )
        return self._system_prompt

    def _messages_for_model(self) -> list[ChatMessage]:
        msgs = [ChatMessage(role="system", content=self.system_prompt())]
        keep = max(1, self.config.history_turns) * 2
        window = self.history[-keep:]
        seen_image = False
        for i in reversed(range(len(window))):
            msg = window[i]
            if msg.role == "user" and msg.image:
                if seen_image:
                    window[i] = replace(msg, image=None)
                seen_image = True
        msgs.extend(window)
        return msgs

    # Main loop
    def send(
        self, text: str, image: Optional[str] = None, *, max_steps: int = 1
    ) -> list[CommandResult]:
        """Submit user text, get a model reply, execute it, return results.

        With max_steps > 1 the loop continues while replies contain commands and
        the model is re-prompted with the fresh picture, up to max_steps turns.
        """
        if self.stopped:
            raise SessionError("Scubadive session closed.")
        self._emit("input.text.append", text=text)
        self.history.append(ChatMessage(role="user", content=text, image=image))
        self.store.append_history("user_text", {"text": text})

        all_results: list[CommandResult] = []
        for step in range(max(1, max_steps)):
            reply = self._ask_model()
            if reply is None:
                break
            self.turn_index += 1
            self.history.append(ChatMessage(role="assistant", content=reply))
            self.store.append_history(
                "assistant_text",
                {"text": reply, "reasoning": self._spec_of_model().reasoning},
            )

            pic = self.picture()
            commands, parse_error = parse_reply(
                reply,
                pic if pic.width > 0 else None,
                max_bytes=self.config.max_command_bytes,
            )
            if parse_error:
                self._emit("command.error", message=parse_error)
            if commands:
                self._emit("computer.commands", commands=[c.raw for c in commands])
                results = self.executor.execute_reply(
                    commands, pic if pic.width > 0 else None
                )
                all_results.extend(results)
                for result in results:
                    self._emit("computer.command.results", result=result.to_wire())
                self._record_feedback(results)
                if any(r.command.name == "hangup" and r.ok for r in results):
                    self.stopped = True
            else:
                self._emit("reply.no_commands", text=reply)
            if self.stopped:
                break
            if step + 1 >= max_steps or not commands:
                break
            shot = self.platform.screenshot()
            self.history.append(
                ChatMessage(
                    role="user",
                    content="Result of the previous commands. Use this picture to decide what to do next.",
                    image=shot.as_base64() if shot.png else None,
                )
            )
        return all_results

    def _ask_model(self) -> Optional[str]:
        messages = self._messages_for_model()
        self._emit(
            "model.request", model=self._spec_of_model().id, messages=len(messages)
        )
        try:
            reply = self.model.complete(messages)
        except ModelError as exc:
            self._emit("model.error", message=str(exc))
            raise
        reply = reply or ""
        self._emit("model.reply", text=reply)
        return reply

    def _record_feedback(self, results: list[CommandResult]) -> None:
        lines = []
        for r in results:
            if r.error:
                lines.append(f"{r.command.raw or r.command.name} -> error: {r.error}")
            else:
                lines.append(f"{r.command.raw or r.command.name} -> ok")
        self.store.append_history(
            "command_result",
            {"results": [r.to_wire() for r in results], "feedback": "\n".join(lines)},
        )

    def _spec_of_model(self) -> ModelSpec:
        spec = getattr(self.model, "spec", None)
        return (
            spec
            if isinstance(spec, ModelSpec)
            else ModelSpec(id="custom", provider="custom")
        )

    # Tasks

    def list_canvases(self) -> list[dict[str, Any]]:
        return self.drawings.canvas_list()
