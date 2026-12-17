import pytest

from scubadive.config import Config, ModelSpec
from scubadive.geometry import Picture
from scubadive.models import ChatMessage
from scubadive.platforms.base import MemoryPlatform, Screenshot
from scubadive.prompts import build_system_prompt
from scubadive.protocol import WireEvent, ProtocolError, computer_commands, event
from scubadive.session import Session
from scubadive.store import TaskStore, TaskStoreError


def test_task_store_lifecycle():
    store = TaskStore()
    assert store.revision() == 0
    t1 = store.create_task(title="First", request="do the first thing")
    t2 = store.create_task(title="Second", request="do the second thing")
    assert t1.id == 1 and t2.id == 2
    assert [t.id for t in store.list_tasks()] == [1, 2]
    activated = store.activate_task(2)
    assert activated.state == "active"
    assert store.get_task(1).state == "queued"
    store.finish_task(2, reason="done")
    assert store.get_task(2).state == "done"
    assert store.get_task(2).reason == "done"
    store.dismiss_task(1, reason="cancelled")
    assert store.get_task(1).hidden is True
    assert len(store.list_tasks(include_hidden=True)) == 2
    with pytest.raises(TaskStoreError):
        store.activate_task(99)


def test_task_store_notes_memory():
    store = TaskStore()
    store.set_note(0, "preferences.md", "likes dark mode")
    store.set_note(0, "memory.md", "name is Scuba")
    store.set_note(1, "notes.md", "task note")
    assert store.get_note(0, "memory.md") == "name is Scuba"
    assert len(store.list_notes(0)) == 2
    assert len(store.list_notes()) == 3
    store.clear_memory()
    assert store.list_notes(0) == []
    assert store.get_note(1, "notes.md") == "task note"


def test_task_store_history_and_snapshot():
    store = TaskStore()
    item_id = store.append_history("user_text", {"text": "hello"})
    assert item_id == "session1/window0/item000001"
    store.create_task(request="x")
    snap = store.snapshot()
    assert snap["revision"] >= 1
    assert snap["tasks"][0]["request"] == "x"
    assert snap["history"][0]["record"]["text"] == "hello"


def test_protocol_event_roundtrip():
    ev = computer_commands([{"type": "move", "x": 1, "y": 2}], event_id="e1")
    data = ev.encode()
    back = WireEvent.decode(data)
    assert back.type == "computer.commands"
    assert back.payload["commands"][0]["x"] == 1
    assert back.event_id == "e1"


def test_protocol_event_directions():
    from scubadive.protocol import CLIENT_EVENTS, SERVER_EVENTS

    assert "session.history" in SERVER_EVENTS
    assert "session.history" not in CLIENT_EVENTS
    assert "input.text.append" in CLIENT_EVENTS
    assert "session.created" in SERVER_EVENTS


def test_task_store_concurrent_creates():
    import threading

    store = TaskStore()
    errors = []
    created = []
    lock = threading.Lock()

    def worker(i):
        try:
            rec = store.create_task(request=f"t{i}")
            with lock:
                created.append(rec.id)
        except Exception as exc:  # pragma: no cover - regression guard
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert sorted(created) == list(range(1, 11))
    assert store.next_task_id() == 11


def test_protocol_errors():
    with pytest.raises(ProtocolError) as ei:
        WireEvent.decode(b"not json")
    assert ei.value.code == "invalid_json"
    with pytest.raises(ProtocolError) as ei:
        WireEvent.decode({} if False else b"[]")
    assert ei.value.code == "invalid_event"
    big = event("input.text.append", text="x" * 70000).encode()
    with pytest.raises(ProtocolError) as ei:
        WireEvent.decode(big)
    assert ei.value.code == "oversized"


class ScriptedModel:
    def __init__(self, replies):
        self.replies = list(replies)
        self.spec = ModelSpec(id="scripted", provider="script", reasoning="low")
        self.calls = []

    def complete(self, messages, **kwargs):
        self.calls.append(messages)
        return self.replies.pop(0) if self.replies else ""


def test_session_send_executes_commands():
    platform = MemoryPlatform()
    model = ScriptedModel(["move 10,20\nclick\nscreenshot"])
    events = []
    cfg = Config(history_turns=4)
    session = Session(model, config=cfg, platform=platform, on_event=events.append)
    results = session.send("click the thing")
    assert [r.command.name for r in results] == ["move", "click", "screenshot"]
    assert all(r.ok for r in results)
    assert platform.pointer().x == 10 and platform.pointer().y == 20
    assert session.executor.screenshot_counter == 1
    types = [e.type for e in session.events]
    assert "input.text.append" in types
    assert "computer.commands" in types
    assert "computer.command.results" in types
    # system prompt includes the command language and picture size
    system = session.system_prompt()
    assert "Start each command on its own line" in system
    assert "1920 x 1080" in system


def test_session_parse_error_skips():
    platform = MemoryPlatform()
    model = ScriptedModel(["move 10,10\nbogus\nclick"])
    session = Session(model, platform=platform)
    results = session.send("go")
    assert len(results) == 1 and results[0].command.name == "move"
    assert any(e.type == "command.error" for e in session.events)


def test_session_model_error():
    from scubadive.models import ModelError

    class Failing:
        spec = ModelSpec(id="f", provider="script")

        def complete(self, messages, **kwargs):
            raise ModelError("boom")

    session = Session(Failing(), platform=MemoryPlatform())
    with pytest.raises(ModelError):
        session.send("hi")


def test_session_multi_step_and_hangup():
    platform = MemoryPlatform()
    model = ScriptedModel(["move 1,1", "hangup"])
    session = Session(model, platform=platform)
    results = session.send("go", max_steps=3)
    assert [r.command.name for r in results] == ["move", "hangup"]
    assert session.stopped


def test_session_system_prompt_includes_notes():
    platform = MemoryPlatform()
    store = TaskStore()
    store.set_note(0, "preferences.md", "prefers short answers")
    session = Session(ScriptedModel([]), platform=platform, store=store)
    assert "prefers short answers" in session.system_prompt()


def test_config_from_dict_and_defaults():
    cfg = Config.from_dict(
        {
            "default_model": "local",
            "models": [
                {
                    "id": "local",
                    "provider": "openai-compatible",
                    "model": "qwen",
                    "base_url": "http://localhost:11434/v1",
                }
            ],
            "history_turns": 3,
        }
    )
    assert cfg.default_model == "local"
    spec = cfg.model()
    assert spec.model == "qwen" and cfg.history_turns == 3
    echo = Config.default().model()
    assert echo.provider == "echo"
    with pytest.raises(KeyError):
        Config.default().model("missing")


@pytest.mark.parametrize("name", ["memory", "macos", "windows", "wsl", "linux"])
def test_platform_system_prompt(name):
    platform = MemoryPlatform()
    platform.capabilities.name = name
    session = Session(ScriptedModel([]), platform=platform)
    prompt = session.system_prompt()
    if name in ("memory", "macos"):
        assert prompt == build_system_prompt(
            picture_width=platform.width, picture_height=platform.height
        )
        assert "command+c" in prompt and "symbolic spotlight" in prompt
        assert "local Mac only" in prompt
    else:
        example = "alt+f2" if name == "linux" else "ctrl+escape"
        assert "ctrl+c" in prompt and f"hotkey {example}" in prompt
        assert "command+" not in prompt and "spotlight" not in prompt
        assert "local Mac only" not in prompt


def test_model_messages_keep_latest_screenshot(monkeypatch):
    platform = MemoryPlatform()
    frames = iter([b"first", b"last"])
    monkeypatch.setattr(
        platform, "screenshot", lambda: Screenshot(platform.picture(), next(frames))
    )
    model = ScriptedModel(["click", "click", "hangup"])
    session = Session(model, platform=platform)
    session.send("go", max_steps=3)
    session.history.append(ChatMessage(role="user", content="continue"))
    for messages in (model.calls[-1], session._messages_for_model()):
        assert [m.image for m in messages if m.image] == ["bGFzdA=="]
        assert messages[3].content == session.history[2].content
    assert [m.image for m in session.history if m.image] == ["Zmlyc3Q=", "bGFzdA=="]
