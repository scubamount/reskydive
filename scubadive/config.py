"""Configuration: config file, environment, user model specs."""

from __future__ import annotations

import dataclasses
import json
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ModelSpec:
    """One user-defined model option.

    `id` is the option name shown to users (like "fast" in the app's
    startupModels); `model` is the upstream model or command.
    """

    id: str
    provider: str = "openai-compatible"
    model: str = ""
    label: str = ""
    caption: str = ""
    base_url: str = ""
    api_key: str = ""
    api_key_env: str = ""
    command: list[str] = field(default_factory=list)
    reasoning: str = ""
    temperature: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def resolved_api_key(self) -> str:
        if self.api_key:
            return self.api_key
        if self.api_key_env:
            return os.environ.get(self.api_key_env, "")
        return ""


@dataclass
class Config:
    default_model: str = "echo"
    models: list[ModelSpec] = field(default_factory=list)
    data_dir: Path = field(default_factory=lambda: default_data_dir())
    # Command-language limits (cf. the app's 10 MiB offer / 8192-byte input limits).
    max_command_bytes: int = 8192
    max_reply_bytes: int = 10 * 1024 * 1024
    # Drawing size limits described in the drawing instructions.
    max_picture_points: float = 1e6
    # Number of past turns of the conversation each model request keeps.
    history_turns: int = 8
    # Optional name of saved note files included in the system prompt.
    permanent_memory_words: int = 0
    words_per_note: int = 0
    notes_per_task: int = 0
    # Engine endpoint / protocol (optional; used by the HTTP server).
    host: str = "127.0.0.1"
    port: int = 8765
    # Platform override: "", "macos", "linux", "wsl", "windows", "memory".
    platform: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def default(cls) -> "Config":
        return cls()

    @classmethod
    def load(cls, path: "str | Path | None" = None) -> "Config":
        """Load config from JSON or TOML (or the default config directory)."""
        if path is None:
            path = os.environ.get("SCUBADIVE_CONFIG")
        if path is None:
            path = Path.home() / ".config" / "scubadive" / "config.toml"
            if not path.exists():
                return cls.default()
        p = Path(path).expanduser()
        raw = p.read_bytes()
        if p.suffix == ".json":
            data = json.loads(raw.decode("utf-8"))
        else:
            data = tomllib.loads(raw.decode("utf-8"))
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Config":
        models = [
            ModelSpec(**{k: v for k, v in m.items() if k in field_names(ModelSpec)})
            for m in data.get("models", [])
        ]
        known = field_names(cls)
        kwargs = {k: v for k, v in data.items() if k in known and k != "models"}
        if "data_dir" in kwargs:
            kwargs["data_dir"] = Path(kwargs["data_dir"]).expanduser()
        cfg = cls(models=models, **kwargs)
        return cfg

    def to_dict(self) -> dict[str, Any]:
        d = dataclasses.asdict(self)
        d["data_dir"] = str(self.data_dir)
        return d

    def model(self, model_id: str | None = None) -> ModelSpec:
        wanted = model_id or self.default_model
        for m in self.models:
            if m.id == wanted:
                return m
        if model_id is None and not self.models:
            return ModelSpec(id="echo", provider="echo", model="echo")
        raise KeyError(f"unknown model {wanted!r}")

    def store_path(self) -> Path:
        return Path(self.data_dir) / "scubadive.sqlite3"


def field_names(dc: Any) -> set[str]:
    return {f.name for f in dataclasses.fields(dc)}


def default_data_dir() -> Path:
    env = os.environ.get("SCUBADIVE_DATA_DIR")
    if env:
        return Path(env)
    return Path.home() / ".local" / "share" / "scubadive"
