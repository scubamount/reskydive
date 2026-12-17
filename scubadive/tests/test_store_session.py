import pytest

from scubadive.commands import parse_reply
from scubadive.config import Config, ModelSpec
from scubadive.geometry import Picture
from scubadive.models import ChatMessage
from scubadive.platforms.base import MemoryPlatform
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


def _echo_session(platform, replies, **config_kwargs):
    spec = ModelSpec(
        id="echo-test", provider="echo", extra={"replies": list(replies)}
    )
    session = Session(spec, config=Config(**config_kwargs), platform=platform)
    assert session._spec_of_model().provider == "echo"
    return session


def test_parse_reply_catches_value_error():
    commands, error = parse_reply("click left single 845,465call:desktop:click{...}")
    assert commands == []
    assert error


def test_session_parse_error_retries_with_feedback():
    platform = MemoryPlatform()
    session = _echo_session(
        platform, ["click left [single] [10,10]", "click 10,10"], history_turns=4
    )
    results = session.send("go", max_steps=3)
    assert len(results) == 1
    assert any(e[0] == "click" for e in platform.events)
    assert any(
        m.role == "user" and "could not be parsed" in m.content
        for m in session.history
    )


def test_session_first_message_gets_screenshot():
    class PngPlatform(MemoryPlatform):
        def screenshot(self, display_id=""):
            shot = super().screenshot(display_id)
            shot.png = b"\x89PNG\r\n"
            return shot

    session = _echo_session(PngPlatform(), ["move 1,1"])
    session.send("first task")
    assert session.history[0].role == "user"
    assert session.history[0].image is not None

    session = _echo_session(MemoryPlatform(), ["move 1,1"])
    session.send("first task")
    assert session.history[0].image is None


def test_session_feedback_in_next_user_message():
    platform = MemoryPlatform()
    session = _echo_session(platform, ["move 1,1", "move 2,2"], history_turns=4)
    session.send("go", max_steps=2)
    user_messages = [m for m in session.history if m.role == "user"]
    assert len(user_messages) == 2
    assert "-> ok" in user_messages[1].content


def test_session_keeps_task_message_in_long_runs():
    platform = MemoryPlatform()
    task = "find the hidden button"
    session = _echo_session(
        platform,
        ["move 1,1", "move 2,2", "move 3,3", "move 4,4"],
        history_turns=1,
    )
    session.send(task, max_steps=4)
    msgs = session._messages_for_model()
    assert any(m.content == "Task: " + task for m in msgs)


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
