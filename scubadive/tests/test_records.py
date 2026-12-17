import io
import json

import pytest

from scubadive import MemoryPlatform, ModelSpec, Session, get_platform, parse_commands
from scubadive.cli import main
from scubadive.records import replay
from scubadive.tests.test_session_lifecycle import service

DEMO = "circle 80,60,12 red\nclick 80,60\nclick 80,60"


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_two_click_record_agrees_across_cli_and_http(tmp_path, capsys):
    literal, model = tmp_path / "literal.jsonl", tmp_path / "model.jsonl"
    assert main(["exec", "--record", str(literal), DEMO]) == 0
    assert main(["run", "--model", "echo", "--record", str(model), "test"]) == 0
    rows = load(literal)
    assert [r["effect"] for r in rows] == ["local", "dismissed", "dispatched"]
    assert all(r["evidence"] == "simulated" and r["target"] == "memory" for r in rows)
    assert rows == load(model)
    with service(ModelSpec(id="e", provider="echo", extra={"reply": DEMO})) as (req, _):
        sid = req("POST", "", {})[1]["id"]
        status, body = req("POST", f"/{sid}/input", {"text": "test"})
        assert status == 200 and body["record"] == rows
    capsys.readouterr()
    assert main(["replay", str(literal)]) == 0
    out = capsys.readouterr().out
    assert "dismissed" in out and "dispatched" in out and "simulated" in out


def test_only_allowlisted_metadata_reaches_disk_and_file_creation_is_exclusive(tmp_path):
    path = tmp_path / "record.jsonl"
    batch = "text privateNote\npress z\nlabel 40,40 : privateLabel\nup left\nclick"
    assert main(["exec", "--record", str(path), batch]) == 1
    before = path.read_text()
    assert not any(word in before for word in ("privateNote", "privateLabel", '"z"', "Mouse button"))
    assert [r["effect"] for r in load(path)] == ["dispatched", "dispatched", "local", "failed", "skipped"]
    assert main(["exec", "--record", str(path), "click"]) == 1
    assert path.read_text() == before


def test_invalid_only_reply_is_recorded_without_prompt(tmp_path):
    path, cfg = tmp_path / "record.jsonl", tmp_path / "config.toml"
    cfg.write_text('[[models]]\nid="echo"\nprovider="echo"\n[models.extra]\nreply="bad"\n')
    assert main(["--config", str(cfg), "run", "--record", str(path), "privatePrompt"]) == 1
    assert load(path)[0]["effect"] == "rejected"
    assert "privatePrompt" not in path.read_text()


def test_replay_cannot_execute_commands_or_create_platforms(tmp_path, monkeypatch, capsys):
    path = tmp_path / "record.jsonl"
    assert main(["exec", "--record", str(path), DEMO]) == 0
    capsys.readouterr()

    def forbidden(*args, **kwargs):
        pytest.fail("replay tried to use a platform")

    monkeypatch.setenv("SCUBADIVE_PLATFORM", "linux")
    monkeypatch.setenv("SCUBADIVE_CONFIG", str(tmp_path / "missing"))
    monkeypatch.setattr("scubadive.cli.get_platform", forbidden)
    monkeypatch.setattr("scubadive.session.get_platform", forbidden)
    assert main(["replay", str(path)]) == 0
    row = load(path)[0]
    for problem in ({**row, "command": "click"}, {**row, "action": "privatePayload"},
                    {**row, "target": []}, {**row, "v": True}, {}, None):
        path.write_text(json.dumps(problem))
        assert main(["replay", str(path)]) == 1
    assert "privatePayload" not in str(capsys.readouterr())


def test_review_distinguishes_dispatched_from_observed_and_declined():
    class Model:
        def complete(self, messages):
            return "click"

    p = MemoryPlatform(name="linux")
    choices = iter([False, True, True, True])
    seen = iter([None, True, False])
    s = Session(Model(), platform=p, live=True, review=lambda line: next(choices),
                observe=lambda result: next(seen))
    for evidence in ("none", "unverified", "observed", "mismatch"):
        s.send("click")
        assert s.record[0]["evidence"] == evidence
        assert bool(s.last_error) == (evidence in ("none", "mismatch"))
    assert len(p.events) == 3


def test_zero_scroll_never_claims_delivery_or_calls_the_observer():
    class Model:
        def complete(self, messages):
            return "scroll 0,0"

    p = MemoryPlatform(name="linux")
    session = Session(Model(), platform=p, live=True, review=lambda _: True,
                      observe=lambda _: pytest.fail("no scroll was dispatched"))
    try:
        assert session.send("no movement")[0].ok
        assert not p.events
        row, = session.record
        assert (row["effect"], row["evidence"]) == ("local", "none")
    finally:
        session.close()


def test_an_empty_release_never_claims_delivery_or_calls_the_observer():
    class Model:
        def complete(self, messages):
            return "release"

    p = MemoryPlatform(name="linux")
    s = Session(Model(), platform=p, live=True, review=lambda _: True, observe=lambda _: True)
    assert s.send("release")[0].ok and not p.events
    assert (s.record[0]["effect"], s.record[0]["evidence"]) == ("local", "none")
    s.executor.execute_reply(parse_commands("hold shift"))
    assert s.send("release")[0].ok
    assert p.events[-1][0] == "key_up"
    assert (s.record[0]["effect"], s.record[0]["evidence"]) == ("dispatched", "observed")


def test_rejected_proposal_has_a_safe_reason_and_matches_literal_record(tmp_path):
    path = tmp_path / "invalid.jsonl"
    commands = "click\nunknown privateWord"
    assert main(["exec", "--record", str(path), commands]) == 1
    s = Session(ModelSpec(id="demo", provider="echo", extra={"reply": commands}))
    s.send("work")
    assert s.record == load(path)
    assert s.record[0]["action"] == "click" and s.record[0]["reason"] == "invalid_reply"
    assert "privateWord" not in path.read_text()
    assert main(["replay", str(path)]) == 0


def test_replay_rejects_impossible_evidence(tmp_path):
    path = tmp_path / "bad.jsonl"
    assert main(["exec", "--record", str(path), "click"]) == 0
    row = load(path)[0]
    path.write_text(json.dumps({**row, "evidence": "observed"}))
    assert main(["replay", str(path)]) == 1


def record_fixture(tmp_path, monkeypatch, platform, mode, commands, status):
    monkeypatch.setattr("scubadive.cli.get_platform", lambda _: platform)
    monkeypatch.setattr("scubadive.session.get_platform", lambda _: platform)
    path, cfg = tmp_path / "actions.jsonl", tmp_path / "model.toml"
    cfg.write_text('[[models]]\nid="echo"\nprovider="echo"\n[models.extra]\nreply=' + json.dumps(commands))
    arg = commands if mode == "exec" else "do it"
    assert main(["--config", str(cfg), mode, "--record", str(path), arg]) == status
    assert main(["replay", str(path)]) == 0
    return load(path)


@pytest.mark.parametrize("mode", ["exec", "run"])
def test_record_keeps_completed_and_interrupted_commands(mode, tmp_path, monkeypatch):
    class Interrupted(MemoryPlatform):
        def click(self, button="left", count=1):
            super().click(button, count)
            raise KeyboardInterrupt

    p = Interrupted()
    rows = record_fixture(tmp_path, monkeypatch, p, mode, "move 5,5\nclick\ntext notRun", 130)
    assert [e[0] for e in p.events] == ["move", "click", "mouse_up"]
    assert [(r["action"], r["effect"], r["reason"]) for r in rows] == [
        ("move", "dispatched", "none"), ("click", "failed", "interrupted")
    ]


@pytest.mark.parametrize("mode", ["exec", "run"])
def test_automatic_release_failure_reaches_the_record(mode, tmp_path, monkeypatch):
    class Stuck(MemoryPlatform):
        def key_up(self, key, modifiers=None):
            raise OSError("private failure")

    p = Stuck()
    rows = record_fixture(tmp_path, monkeypatch, p, mode, "hold shift", 1)
    assert p._keys == {"shift"}
    assert [(r["action"], r["effect"], r["reason"]) for r in rows] == [
        ("hold", "dispatched", "none"), ("release", "failed", "cleanup_error")
    ]
    assert "private" not in str(rows) and "shift" not in str(rows)


def test_impossible_local_input_and_false_cleanup_are_rejected():
    row = {"v": 1, "action": "text", "target": "linux", "decision": "permitted",
           "effect": "local", "reason": "none", "evidence": "none"}
    for invalid in (row, {**row, "effect": "failed", "reason": "cleanup_error"},
                    {**row, "decision": "rejected", "effect": "rejected", "reason": "empty_reply"}):
        with pytest.raises(ValueError, match="Invalid action record"):
            list(replay(io.StringIO(json.dumps(invalid))))


def test_literal_dry_run_keeps_adapter_name_without_claiming_input(tmp_path, monkeypatch):
    platform = get_platform("linux", dry_run=True)
    monkeypatch.setattr("scubadive.cli.get_platform", lambda _: platform)
    path = tmp_path / "record.jsonl"
    assert main(["exec", "--live", "--platform", "linux", "--record", str(path), "click"]) == 0
    row, = load(path)
    assert (row["target"], row["evidence"]) == ("linux", "simulated")


@pytest.mark.parametrize("name", ["linux", "macos", "windows", "wsl"])
def test_native_dry_run_cannot_claim_observed_input(name):
    class Model:
        def complete(self, messages):
            return "click 80,60"

    calls = []
    session = Session(Model(), platform=get_platform(name, dry_run=True), live=True,
                      review=lambda _: True, observe=lambda result: calls.append(result) or True)
    try:
        assert session.send("click")[0].ok
        row, = session.record
        assert row["target"] == name and row["evidence"] == "simulated"
        assert not calls
        assert list(replay(io.StringIO(json.dumps(row)))) == [
            f"  1  {name}  click  permitted  dispatched  simulated"
        ]
    finally:
        session.close()
