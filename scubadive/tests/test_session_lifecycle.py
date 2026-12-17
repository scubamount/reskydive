import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Event, Thread
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest

from scubadive import Config, MemoryPlatform, ModelSpec, Session, TaskStore
from scubadive.cli import main
from scubadive.executor import ExecutorError
from scubadive.models import ModelError
from scubadive.server import make_server
from scubadive.session import SessionError
from scubadive.tests.test_observations import Frames


@contextmanager
def service(spec, **kwargs):
    server = make_server(Config(default_model=spec.id, models=[spec]), port=0, **kwargs)
    t = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    t.start()

    def request(method, path, obj=None):
        data = json.dumps(obj).encode() if obj is not None else None
        req = Request(f"http://127.0.0.1:{server.server_port}/v1/session" + path,
                      data=data, method=method, headers={"Content-Type": "application/json"})
        try:
            response = urlopen(req, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            return response.status, json.load(response)

    try:
        yield request, server.app
    finally:
        server.shutdown()
        server.server_close()
        t.join(3)


def test_drains_do_not_disconnect_event_delivery_and_sessions_do_not_share_queues():
    spec = ModelSpec(id="e", provider="echo", extra={"replies": ["move 1,1", "move 2,2", "down left"]})
    with service(spec, platform_name="memory") as (req, app):
        sid = "/" + req("POST", "", {})[1]["id"]
        for expected in spec.extra["replies"].copy():
            assert req("POST", sid + "/input", {"text": "go"})[0] == 200
            events = req("GET", sid + "/events")[1]["events"]
            assert [e["commands"] for e in events if e["type"] == "computer.commands"] == [[expected]]
            assert req("GET", sid + "/events")[1]["events"] == []
        other = "/" + req("POST", "", {})[1]["id"]
        assert req("POST", other + "/input", {"text": "go"})[1]["results"][0]["command"] == "move 1,1"
        s = app.sessions[sid[1:]]
        assert s.platform._buttons == {"left"}
        assert req("DELETE", sid)[0] == 200
        assert s.stopped and not s.platform._buttons
        assert req("POST", sid + "/input", {"text": "go"})[0] == 404
        assert req("DELETE", sid)[0] == 404
        remaining = app.sessions[other[1:]]
    assert remaining.stopped


def test_api_rejects_malformed_input_and_reports_turn_failures():
    spec = ModelSpec(id="e", provider="echo", extra={"replies": ["invalid", "", "up left", "hangup"]})
    with service(spec, platform_name="memory") as (req, _):
        sid = "/" + req("POST", "", {})[1]["id"]
        path = sid + "/input"
        for invalid in ([], {"text": None}, {"text": "go", "max_steps": -1},
                        {"text": "go", "live": True}, {"text": "go", "vision": True}):
            assert req("POST", path, invalid)[0] == 400
        for _ in range(3):
            status, body = req("POST", path, {"text": "work"})
            assert status == 422 and not body["ok"] and body["error"]
        assert req("POST", path, {"text": "work"})[1]["ok"]
        assert req("POST", path, {"text": "work"})[0] == 409


def test_serve_never_enables_live_input_from_config(monkeypatch):
    monkeypatch.setenv("SCUBADIVE_PLATFORM", "windows")
    with make_server(Config(platform="windows"), port=0) as server:
        assert server.app.platform_name == "memory"
    with pytest.raises(ValueError, match="memory"):
        make_server(Config(), port=0, platform_name="linux")


def test_http_preserves_prior_receipts_if_provider_fails_mid_turn():
    def provider(messages):
        if len(messages) > 2:
            raise RuntimeError("private provider detail")
        return "click 3,5"

    with service(ModelSpec(id="script", provider="script", extra={"fn": provider})) as (req, _):
        sid = req("POST", "", {})[1]["id"]
        status, body = req("POST", f"/{sid}/input", {"text": "go", "max_steps": 2})
        assert status == 502 and not body["ok"]
        assert "private" not in json.dumps(body)
        assert [(r["effect"], r["reason"]) for r in body["record"]] == [
            ("dispatched", "none"), ("rejected", "session_error")
        ]


@pytest.mark.parametrize("failure", [ModelError, URLError, RuntimeError])
def test_provider_details_never_reach_cli_or_http_events(failure, tmp_path, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise failure("fixture-private-detail")

    monkeypatch.setattr("scubadive.models.urllib.request.urlopen", fail)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = tmp_path / "offline.toml"
    cfg.write_text('[[models]]\nid="fixture"\nprovider="http"\nbase_url="http://fixture.invalid"\n')
    assert main(["--config", str(cfg), "run", "--model", "fixture", "--verbose", "go"]) == 1
    output = capsys.readouterr()
    with service(Config.load(cfg).models[0]) as (req, _):
        sid = "/" + req("POST", "", {})[1]["id"]
        status, body = req("POST", sid + "/input", {"text": "go"})
        events = req("GET", sid + "/events")[1]["events"]
        assert status == 502 and any(e["type"] == "model.error" for e in events)
        assert "fixture-private-detail" not in json.dumps([body, events])
    assert "fixture-private-detail" not in output.err + output.out


def test_failed_request_leaves_no_unmatched_prompt_or_stale_holds():
    requests = []

    def model(messages):
        requests.append(messages)
        if len(requests) == 2:
            raise ModelError("fixture failure")
        return "down left" if len(requests) == 1 else "inspect"

    s = Session(ModelSpec(id="script", provider="script", extra={"fn": model}))
    try:
        s.send("hold")
        with pytest.raises(ModelError):
            s.send("failed request")
        assert not s.executor.any_held
        s.send("retry")
        assert [m.role for m in requests[-1]] == ["system", "user", "assistant", "user"]
        assert "failed request" not in requests[-1][-1].content
        assert "released" in requests[-1][-1].content and "held" not in requests[-1][-1].content
    finally:
        s.close()


@pytest.mark.parametrize("pause_at", ["model", "review", "action"])
def test_close_cancels_remaining_actions(pause_at):
    entered, resume = Event(), Event()
    calls = []

    def pause(stage):
        calls.append(stage)
        if pause_at == stage:
            entered.set()
            assert resume.wait(3)

    class PausedClick(MemoryPlatform):
        def click(self, button="left", count=1):
            super().click(button, count)
            pause("action")

    def model(messages):
        pause("model")
        return "click\ntext second" if pause_at == "action" else "click"

    def approve(command):
        pause("review")
        return True

    p = PausedClick()
    s = Session(ModelSpec(id="m", provider="script", extra={"fn": model}), platform=p,
                live=pause_at != "action", review=approve)
    with ThreadPoolExecutor(2) as pool:
        turn = pool.submit(s.send, "go", max_steps=2)
        try:
            assert entered.wait(2)
            close = pool.submit(s.close)
            assert s._closing.wait(2)
        finally:
            resume.set()
        close.result(timeout=3)
        if pause_at == "action":
            assert [e[0] for e in p.events] == ["click"]
            assert s.record[0]["effect"] == "dispatched"
        else:
            assert not p.events and calls == (["model"] if pause_at == "model" else ["model", "review"])
        with pytest.raises(SessionError, match="closed"):
            turn.result(timeout=3)


@pytest.mark.parametrize(("command", "pause_after", "expected"), [
    ("click 1,2", 1, ["move"]),
    ("drag 1,2 3,4 5,6", 1, ["move"]),
    ("drag 1,2 3,4 5,6", 3, ["move", "mouse_down", "move", "mouse_up"]),
    ("press ctrl+k", 1, ["key_down", "key_up"]),
    ("hold ctrl+k", 1, ["key_down", "key_up"]),
])
def test_close_during_gesture_only_allows_cleanup(command, pause_after, expected):
    entered, resume = Event(), Event()

    class Paused(MemoryPlatform):
        def pause(self):
            if len(self.events) == pause_after:
                entered.set()
                assert resume.wait(3)

        def move_to(self, x, y, duration_ms=0):
            super().move_to(x, y, duration_ms)
            self.pause()

        def key_down(self, key, modifiers=None):
            super().key_down(key, modifiers)
            self.pause()

    p = Paused()
    spec = ModelSpec(id="m", provider="script", extra={"fn": lambda messages: command})
    s = Session(spec, platform=p, live=not command.startswith("hold"), review=lambda raw: raw == command)
    with ThreadPoolExecutor(2) as pool:
        turn = pool.submit(s.send, "go")
        try:
            assert entered.wait(2)
            close = pool.submit(s.close)
            assert s._closing.wait(2)
        finally:
            resume.set()
        close.result(timeout=3)
        assert [e[0] for e in p.events] == expected
        assert not s.executor.any_held
        assert [(r["effect"], r["reason"]) for r in s.record] == [("failed", "interrupted")]
        with pytest.raises(SessionError, match="closed"):
            turn.result(timeout=3)


def test_cancelled_chord_retains_both_interruption_and_failed_cleanup():
    class Stuck(MemoryPlatform):
        def key_down(self, key, modifiers=None):
            super().key_down(key, modifiers)
            session._closing.set()

        def key_up(self, key, modifiers=None):
            raise OSError("release failed")

    platform = Stuck()
    spec = ModelSpec(id="m", provider="script", extra={"fn": lambda messages: "press ctrl+k"})
    session = Session(spec, platform=platform, live=True, review=lambda _: True)
    with pytest.raises(ExecutorError, match="Could not release"):
        session.send("go")
    with pytest.raises(ExecutorError, match="Could not release"):
        session.close()
    assert platform._keys == {"ctrl"} and session.executor.any_held
    assert [(r["action"], r["reason"]) for r in session.record] == [
        ("press", "interrupted"), ("release", "cleanup_error")
    ]


def test_same_session_serializes_turns_different_sessions_do_not_block():
    entered, finish, overlap = Event(), Event(), Event()

    def model(messages):
        if messages[-1].content == "first":
            entered.set()
            assert finish.wait(4)
        elif "second" in messages[-1].content and not finish.is_set():
            overlap.set()
        return "inspect"

    spec = ModelSpec(id="script", provider="script", extra={"fn": model})
    with service(spec, platform_name="memory") as (req, _):
        paths = ["/" + req("POST", "", {})[1]["id"] + "/input" for _ in range(2)]
        with ThreadPoolExecutor(2) as pool:
            first = pool.submit(req, "POST", paths[0], {"text": "first"})
            assert entered.wait(2)
            second = pool.submit(req, "POST", paths[0], {"text": "second"})
            try:
                assert req("POST", paths[1], {"text": "third"})[0] == 200
                assert not overlap.wait(0.15)
            finally:
                finish.set()
            assert first.result()[0] == second.result()[0] == 200


def test_trusted_http_fixture_supplies_changed_observations_only_to_model():
    calls = []

    def model(messages):
        calls.append(messages[-1])
        return "up left" if len(calls) == 1 else "click 0,0"

    spec = ModelSpec(id="script", provider="script", extra={"fn": model})
    with service(spec, observation_source=Frames) as (req, _):
        sid = "/" + req("POST", "", {})[1]["id"]
        status, body = req("POST", sid + "/input", {"text": "go", "max_steps": 2})
        assert status == 422 and [r["ok"] for r in body["results"]] == [False, True]
        assert calls[0].image and calls[1].image != calls[0].image
        assert "not held" in calls[1].content
        assert calls[0].image not in json.dumps(req("GET", sid + "/events"))


def test_task_commands_change_the_external_store_and_survive_reopen(tmp_path):
    path = tmp_path / "tasks.sqlite3"
    store = TaskStore(path)
    store.create_task("First")
    store.create_task("Second", state="queued")
    model = ModelSpec(id="e", provider="echo", extra={"replies": [
        "task activate 2", "task finish 2 ok", "task dismiss 1 no", "task finish 99",
    ]})
    s = Session(model, store=store, platform=MemoryPlatform())
    assert s.send("go")[0].ok and store.get_task(2).state == "active"
    assert s.send("go")[0].ok and s.send("go")[0].ok
    assert not s.send("go")[0].ok
    s.close()
    assert store.get_task(1).hidden
    store.close()
    reopened = TaskStore(path)
    assert reopened.get_task(2).state == "done" and reopened.get_task(2).reason == "ok"
    reopened.close()
