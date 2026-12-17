"""Chat model providers with pluggable user-supplied models.

Every provider turns a list of ChatMessage into a ChatModel reply. The
built-in providers are:

* ``echo``      -- offline deterministic replies (good for tests)
* ``openai-compatible`` -- any OpenAI /v1/chat/completions endpoint (Ollama,
  vLLM, LM Studio, llama.cpp server, OpenAI, OpenRouter, ...)
* ``command``   -- run a local CLI command; the prompt goes to stdin and the
  stdout text is the model reply
* ``script``    -- Python callable registered in-process (for tests/embedding)

Models are described by ``ModelSpec`` in scubadive.config.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Optional, Protocol

from .config import ModelSpec


class ModelError(Exception):
    """Raised when a model provider fails to produce a reply."""


@dataclass
class ChatMessage:
    role: str  # "system" | "user" | "assistant" | "tool"
    content: str = ""
    image: Optional[str] = None  # base64 PNG/JPEG for vision-capable models
    name: str = ""

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.name:
            d["name"] = self.name
        return d


@dataclass
class ChatModel:
    """Base chat model interface."""

    spec: ModelSpec

    def complete(self, messages: list[ChatMessage], **kwargs: Any) -> str:
        raise NotImplementedError

    def __call__(self, messages: list[ChatMessage], **kwargs: Any) -> str:
        return self.complete(messages, **kwargs)


@dataclass
class ModelResponse:
    text: str
    model: str = ""
    usage: dict[str, Any] = field(default_factory=dict)
    raw: Any = None


class _Provider(Protocol):
    def __call__(
        self, spec: ModelSpec, messages: list[ChatMessage], **kwargs: Any
    ) -> ModelResponse: ...


class EchoModel(ChatModel):
    """Deterministic offline model.

    Replies with whatever is configured in ``spec.extra["reply"]`` (a string
    or a list popped in order); otherwise repeats the last user message as a
    single comment-free command. ``spec.extra["sleep_ms"]`` can add a
    ``sleepMILLISECONDS`` line.
    """

    def complete(self, messages: list[ChatMessage], **kwargs: Any) -> str:
        queue = self.spec.extra.get("replies")
        if isinstance(queue, list) and queue:
            return str(queue.pop(0))
        reply = self.spec.extra.get("reply")
        if reply is not None:
            return str(reply)
        return ""

    __call__ = complete


def _messages_to_openai(messages: list[ChatMessage]) -> list[dict[str, Any]]:
    out = []
    for m in messages:
        if m.image and m.role == "user":
            out.append(
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": m.content},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{m.image}"},
                        },
                    ],
                }
            )
        else:
            out.append({"role": m.role, "content": m.content})
    return out


class OpenAICompatibleModel(ChatModel):
    """POST /v1/chat/completions to any OpenAI-compatible server."""

    def __init__(self, spec: ModelSpec):
        self.spec = spec

    def _endpoint(self) -> str:
        base = (
            self.spec.base_url
            or os.environ.get("OPENAI_BASE_URL")
            or "https://api.openai.com/v1"
        ).rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return base + "/chat/completions"

    def complete(self, messages: list[ChatMessage], **kwargs: Any) -> str:
        body: dict[str, Any] = {
            "model": self.spec.model or kwargs.get("model") or self.spec.id,
            "messages": _messages_to_openai(messages),
            "stream": False,
        }
        if self.spec.temperature is not None:
            body["temperature"] = self.spec.temperature
        elif "temperature" in kwargs and kwargs["temperature"] is not None:
            body["temperature"] = kwargs["temperature"]
        for k, v in self.spec.extra.items():
            if k in ("replies", "reply"):
                continue
            body.setdefault(k, v)
        data = json.dumps(body).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        key = self.spec.resolved_api_key()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        req = urllib.request.Request(
            self._endpoint(), data=data, headers=headers, method="POST"
        )
        timeout = float(kwargs.get("timeout") or self.spec.extra.get("timeout") or 120)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:500]
            raise ModelError(f"model HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise ModelError(f"model connection failed: {exc.reason}") from exc
        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelError(f"unexpected model response: {payload!r}") from exc
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            )
        return content or ""


class CommandModel(ChatModel):
    """Run a local command. Prompt is passed as JSON on stdin, reply on stdout."""

    def complete(self, messages: list[ChatMessage], **kwargs: Any) -> str:
        args = list(self.spec.command)
        if not args:
            raise ModelError("command model has no command")
        prompt = "\n\n".join(f"{m.role}: {m.content}" for m in messages)
        env = dict(os.environ)
        if self.spec.resolved_api_key():
            env.setdefault("SCUBADIVE_MODEL_API_KEY", self.spec.resolved_api_key())
        # The newest screenshot is written to a temporary PNG so command models
        # (local CLIs) can see the screen; its path is in the payload and in
        # SCUBADIVE_IMAGE.
        image = next((m.image for m in reversed(messages) if m.image), None)
        image_path = None
        if image:
            fd, image_path = tempfile.mkstemp(prefix="scubadive-", suffix=".png")
            with os.fdopen(fd, "wb") as fh:
                fh.write(base64.b64decode(image))
            env["SCUBADIVE_IMAGE"] = image_path
        payload = json.dumps(
            {
                "model": self.spec.model or self.spec.id,
                "messages": [m.to_dict() for m in messages],
                "prompt": prompt,
                "reasoning": self.spec.reasoning,
                "image_path": image_path,
            }
        )
        try:
            proc = subprocess.run(
                args,
                input=payload.encode("utf-8"),
                capture_output=True,
                env=env,
                timeout=float(kwargs.get("timeout") or 120),
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ModelError(f"command model failed: {exc}") from exc
        finally:
            if image_path:
                try:
                    os.unlink(image_path)
                except OSError:
                    pass
        if proc.returncode != 0:
            raise ModelError(
                f"command model exited {proc.returncode}: {proc.stderr.decode('utf-8', 'replace')[:500]}"
            )
        return proc.stdout.decode("utf-8", "replace")


class ScriptModel(ChatModel):
    """In-process Python callable: fn(messages, **kwargs) -> str."""

    def __init__(self, spec: ModelSpec, fn: Callable[..., str] | None = None):
        self.spec = spec
        self.fn = fn or spec.extra.get("fn")

    def complete(self, messages: list[ChatMessage], **kwargs: Any) -> str:
        if self.fn is None:
            raise ModelError("script model has no callable")
        out = self.fn(messages, **kwargs)
        if isinstance(out, ModelResponse):
            return out.text
        return str(out)


class ModelRegistry:
    """Resolves ModelSpec ids to ChatModel instances."""

    def __init__(self, specs: Optional[Iterable[ModelSpec]] = None):
        self._specs: dict[str, ModelSpec] = {}
        for spec in specs or []:
            self.register(spec)

    def register(self, spec: ModelSpec) -> None:
        self._specs[spec.id] = spec

    def specs(self) -> list[ModelSpec]:
        return list(self._specs.values())

    def spec(self, model_id: str) -> ModelSpec:
        if model_id not in self._specs:
            raise KeyError(f"unknown model {model_id!r}")
        return self._specs[model_id]

    def get(self, model_id: str) -> ChatModel:
        spec = self.spec(model_id)
        provider = spec.provider.lower()
        if provider == "echo":
            return EchoModel(spec)
        if provider in ("openai", "openai-compatible", "openai_compatible", "http"):
            return OpenAICompatibleModel(spec)
        if provider in ("command", "cli", "exec"):
            return CommandModel(spec)
        if provider in ("script", "python"):
            return ScriptModel(spec)
        raise ModelError(f"unknown model provider {spec.provider!r}")

    def complete(
        self, model_id: str, messages: list[ChatMessage], **kwargs: Any
    ) -> str:
        return self.get(model_id).complete(messages, **kwargs)
