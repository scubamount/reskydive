"""Review model commands, report outcomes, and attach only the current opt-in frame."""

from __future__ import annotations

import base64
import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Protocol

from .commands import parse_reply
from .config import Config, ModelSpec
from .executor import CommandResult, DesktopExecutor
from .geometry import Picture
from .models import ChatMessage, ChatModel, ModelError, ModelRegistry
from .platforms import MemoryPlatform, Screenshot, detect_platform, get_platform
from .prompts import build_system_prompt
from .records import cleanup_failure, receipt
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


class _Model(Protocol):
    def complete(self, messages: list[ChatMessage]) -> str: ...


class Session:
    """One desktop-control conversation."""

    def __init__(
        self,
        model: _Model | ModelSpec | str | None = None,
        *,
        config: Optional[Config] = None,
        platform: Any = None,
        executor: Optional[DesktopExecutor] = None,
        store: Optional[TaskStore] = None,
        registry: Optional[ModelRegistry] = None,
        on_event: Optional[Callable[[SessionEvent], None]] = None,
        platform_name: Optional[str] = None,
        system_prompt_extra: str = "",
        live: bool = False,
        vision: bool = False,
        review: Callable[[str], bool] | None = None,
        observe: Callable[[CommandResult], bool | None] | None = None,
    ):
        self.config = config or Config.default()
        self.live = live
        self.vision = vision
        self.review = review
        self.observe = observe
        self.record: list[dict] = []
        if live and review is None:
            raise SessionError("Live model actions require a review callback.")
        if executor is not None:
            if platform is not None and platform is not executor.platform:
                raise SessionError("Executor and session must use the same platform.")
            if executor.allow_capture and not vision:
                raise SessionError("A capture-enabled executor requires vision=True.")
            platform = executor.platform
        if platform is None:
            if not (live or vision) and platform_name not in (None, "memory", "mock", "test"):
                raise SessionError("Native platforms require live input or vision opt-in.")
            name = (platform_name or self.config.platform or detect_platform()) if live or vision else "memory"
            platform = get_platform(name)
        if not live and platform.name != "memory" and (not vision or executor is not None):
            raise SessionError("Native input requires live=True.")
        self.source = platform
        if not live and platform.name != "memory":
            # A visual rehearsal observes the real display but never sends input to it.
            pic = platform.picture()
            platform = MemoryPlatform(width=pic.width, height=pic.height)
        self.platform = platform
        self.executor = executor or DesktopExecutor(platform, allow_capture=live and vision)
        self.drawings = self.executor.drawings
        self.last_error = ""
        self._feedback = ""
        self.lock = threading.RLock()
        self._closing = self.executor.cancel_requested
        self.on_event = on_event
        self.events: list[SessionEvent] = []
        self.history: list[ChatMessage] = []
        self.turn_index = 0
        self.stopped = False
        self.system_prompt_extra = system_prompt_extra

        if model is not None and not isinstance(model, (ModelSpec, str)):
            self.model: _Model = model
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
        if (live or vision) and self._spec_of_model().provider.lower() == "echo":
            raise SessionError("The echo demo cannot use live input or vision.")
        store = store or self.executor.store
        self._owns_store = store is None
        self.store = store or TaskStore(":memory:")
        self.executor.store = self.store
        if live:
            self.system_prompt_extra += "\nPropose one command at a time. Do not hold inputs or start timers."
        else:
            self.system_prompt_extra += "\nThis is a rehearsal. No desktop input will be sent."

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
        return self._prompt_for(self.picture())

    def _prompt_for(self, pic: Picture) -> str:
        notes: dict[str, str] = {}
        for note in self.store.list_notes(0):
            contents = self.store.get_note(0, note["path"])
            if contents:
                notes[note["path"]] = contents
        return build_system_prompt(
            picture_width=pic.width,
            picture_height=pic.height,
            extra=self.system_prompt_extra,
            notes=notes or None,
        )

    def _release_inputs(self) -> None:
        self.executor.confirmation = None
        try:
            self.executor.release_all()
        except BaseException:
            self.stopped = True
            if not self.record or self.record[-1]["reason"] != "cleanup_error":
                self.record.append(cleanup_failure(self.platform.name))
            raise

    def close(self) -> None:
        self._closing.set()
        with self.lock:
            self.stopped = True
            self.executor.stopped = True
            try:
                self._release_inputs()
            finally:
                if self._owns_store:
                    self.store.close()
                    self._owns_store = False

    def _check_open(self) -> None:
        if self.stopped or self._closing.is_set():
            raise SessionError("Scubadive session closed.")

    def send(
        self, text: str, image: Optional[str] = None, *, max_steps: int = 1
    ) -> list[CommandResult]:
        with self.lock:
            self.record = []
            self._check_open()
            try:
                return self._send(text, image, max_steps)
            except BaseException:
                if not self.record or self.record[-1]["reason"] not in ("interrupted", "cleanup_error"):
                    self.record.append(receipt(self.platform.name, None, rejection="session_error"))
                self._release_inputs()
                self._feedback = "Previous turn failed. All inputs released."
                raise

    def _record_result(self, result: CommandResult, rejection: str = "") -> None:
        self.record.append(receipt(self.platform.name, result, rejection=rejection,
                                   dry_run=getattr(self.platform, "dry_run", False)))
        if not result.detail.get("interrupted"):
            self._check_open()

    def _frame(self, picture: Picture, supplied: str | None = None) -> str:
        try:
            if supplied is not None:
                shot = Screenshot(picture, base64.b64decode(supplied, validate=True))
            else:
                shot = self.source.screenshot()
            shot.require_png()
        except ValueError as exc:
            raise SessionError("Expected a valid PNG observation.") from exc
        if shot.picture != picture:
            raise SessionError("Display changed. Start a new session.")
        return shot.as_base64()

    def _send(self, text: str, image: str | None, max_steps: int) -> list[CommandResult]:
        if max_steps < 1:
            raise SessionError("max_steps must be positive.")
        self.last_error = ""
        self._emit("input.text.append", text=text)
        self.store.append_history("user_text", {"text": text})
        all_results: list[CommandResult] = []
        for step in range(max_steps):
            self._check_open()
            pic = self.platform.picture()
            target = self.platform.pointer() if self.live else None
            supplied = image if step == 0 else None
            frame = self._frame(pic, supplied) if self.vision or supplied is not None else None
            request = text
            if self._feedback:
                request = f"Previous results:\n{self._feedback}\nGoal: {text}"
            reply = self._ask_model(pic, request, frame)
            self._check_open()
            self.turn_index += 1
            self.history.extend((ChatMessage(role="user", content=request),
                                 ChatMessage(role="assistant", content=reply)))
            self.store.append_history(
                "assistant_text", {"text": reply, "reasoning": self._spec_of_model().reasoning},
            )
            commands, error = parse_reply(
                reply, pic, max_bytes=min(self.config.max_command_bytes, self.config.max_reply_bytes)
            )
            rejection = "invalid_reply" if error else ""
            if commands:
                self._emit("computer.commands", commands=[c.raw for c in commands])
            elif error is None:
                self._emit("reply.no_commands", text=reply)
                error = "No commands in reply."
                rejection = "empty_reply"
            veto = ""
            if self.live and not error:
                self._check_open()
                if (len(commands) != 1 or commands[0].duration_ms
                        or commands[0].name in ("hold", "down", "confirm", "wait", "sleep")
                        or not self._reviewable_state(commands[0].name)):
                    veto, rejection = "Live review requires one self-contained command.", "review_scope"
                elif self.review is None or self.review(commands[0].raw) is not True:
                    veto, rejection = "Review declined.", "review_declined"
                else:
                    self._check_open()
                    if self.platform.picture() != pic or self.platform.pointer() != target:
                        veto, rejection = "Display or pointer changed during review.", "target_changed"
                    elif self.vision and self._frame(pic) != frame:
                        veto, rejection = "Display image changed during review.", "target_changed"
                    elif not self._reviewable_state(commands[0].name):
                        veto, rejection = "Executor state changed during review.", "review_scope"
            self._check_open()
            if error or veto:
                reason = error or veto
                self.last_error = reason
                self._emit("command.error", message=reason)
                results = [CommandResult(c, False, reason, {"skipped": True}) for c in commands]
                for result in results:
                    self._record_result(result, rejection)
                if not results:
                    self.record.append(receipt(self.platform.name, None, rejection=rejection))
                self._release_inputs()
            else:
                results = self.executor.execute_reply(commands, pic, on_result=self._record_result)
                self._check_open()
            all_results.extend(results)
            for result, row in zip(results, self.record[-len(results):]):
                if self.live and self.observe and row["evidence"] == "unverified":
                    observed = self.observe(result)
                    if observed is True:
                        row["evidence"] = "observed"
                    elif observed is False:
                        row["evidence"] = "mismatch"
                        self.last_error = "Observed outcome did not match the requested action."
                        veto = self.last_error
                self._emit("computer.command.results", result=result.to_wire())
                if not result.ok and not self.last_error:
                    self.last_error = result.error
            self._record_feedback(results, error or veto)
            self.stopped = self.executor.stopped
            if self.stopped or veto or not reply.strip():
                break
        return all_results

    def _reviewable_state(self, action: str) -> bool:
        return (self.executor.platform is self.platform and self.executor.confirmation is None
                and (not self.executor.any_held or action in ("release", "hangup")))

    def _ask_model(self, picture: Picture, request: str, image: str | None) -> str:
        keep = max(1, self.config.history_turns) * 2
        messages = [ChatMessage(role="system", content=self._prompt_for(picture)), *self.history[-keep:],
                    ChatMessage(role="user", content=request, image=image)]
        self._emit(
            "model.request", model=self._spec_of_model().id, messages=len(messages)
        )
        self._check_open()
        try:
            reply = self.model.complete(messages) or ""
        except Exception as exc:
            message = "Model request failed. Check the provider and model configuration."
            self._emit("model.error", message=message)
            if isinstance(exc, ModelError) or isinstance(self.model, ChatModel):
                raise ModelError(message) from None
            # An injected Python model can expose its own exception type to its caller.
            raise
        self._emit("model.reply", text=reply)
        return reply

    def _record_feedback(self, results: list[CommandResult], rejection: str | None) -> None:
        lines = [f"Rejected reply: {rejection}"] if rejection else []
        for r, row in zip(results, self.record[-len(results):]):
            status = f"{row['effect']} ({row['evidence']})"
            detail = {k: v for k, v in r.detail.items() if k not in ("text", "reason")}
            lines.append(f"{r.command.name}: {status} {r.error or json.dumps(detail)[:512]}")
        self._feedback = "\n".join(lines)[:4096]
        self.store.append_history(
            "command_result",
            {"results": [r.to_wire() for r in results], "feedback": self._feedback},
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
