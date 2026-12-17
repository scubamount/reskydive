import json

import pytest

from scubadive import Config, MemoryPlatform, ModelSpec, Session
from scubadive.cli import build_parser, main
from scubadive.session import SessionError


def test_missing_config_cannot_fall_back_to_demo(tmp_path, monkeypatch, capsys):
    missing = str(tmp_path / "missing.toml")
    monkeypatch.setenv("SCUBADIVE_PLATFORM", "memory")
    assert main(["--config", missing, "run", "work"]) == 1
    assert "missing.toml" in capsys.readouterr().err
    monkeypatch.setenv("SCUBADIVE_CONFIG", missing)
    with pytest.raises(FileNotFoundError):
        Config.load()


def test_no_model_means_no_implicit_demo(monkeypatch, tmp_path, capsys):
    cfg = tmp_path / "empty.toml"
    cfg.write_text("")
    monkeypatch.setenv("SCUBADIVE_PLATFORM", "memory")
    assert main(["--config", str(cfg), "run", "work"]) == 1
    assert "--model echo" in capsys.readouterr().err
    assert main(["--config", str(cfg), "run", "--model", "echo", "work"]) == 0
    out = capsys.readouterr()
    assert "memory" in out.err and "echo" in out.err


@pytest.mark.parametrize("mode", ["exec", "run"])
@pytest.mark.parametrize("option", ["--l", "--vis"])
def test_desktop_permissions_cannot_be_abbreviated(mode, option):
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args([mode, option, "inspect"])
    assert exc.value.code == 2


@pytest.mark.parametrize("reply", ["", "not-a-command", "up left", "down left\nbad", "stop\nclick"])
def test_run_and_interactive_report_failure(tmp_path, capsys, reply, monkeypatch):
    import io

    cfg = tmp_path / "script.json"
    cfg.write_text(json.dumps({"models": [{"id": "echo", "provider": "echo", "extra": {"reply": reply}}]}))
    args = ["--config", str(cfg), "run", "--platform", "memory"]
    assert main([*args, "work"]) == 1
    assert "error" in capsys.readouterr().err.lower()
    monkeypatch.setattr("sys.stdin", io.StringIO("work\n:quit\n"))
    assert main(args) == 1
    assert "error" in capsys.readouterr().err.lower()


def test_exec_rejects_prefix_and_empty_batch(capsys):
    for reply in ("click\nunknown", ""):
        assert main(["exec", "--platform", "memory", reply]) == 1
        assert "ok\tclick" not in capsys.readouterr().out


def test_native_selection_requires_explicit_input_permission(monkeypatch, tmp_path, capsys):
    # Never construct a native adapter, even if a safety check regresses.
    def memory_only(name):
        assert name == "memory"
        return MemoryPlatform()

    monkeypatch.setattr("scubadive.cli.get_platform", memory_only)
    monkeypatch.setattr("scubadive.session.get_platform", memory_only)
    monkeypatch.setenv("SCUBADIVE_PLATFORM", "windows")
    cfg = tmp_path / "local.toml"
    cfg.write_text('platform = "linux"')
    assert main(["--config", str(cfg), "exec", "click"]) == 0
    assert "memory" in capsys.readouterr().err
    assert main(["exec", "--platform", "linux", "click"]) == 1
    assert "--live" in capsys.readouterr().err
    assert main(["run", "--model", "echo", "--live", "work"]) == 1
    assert "echo" in capsys.readouterr().err.lower()
    with pytest.raises(SessionError, match="live"):
        Session(ModelSpec(id="demo", provider="echo"), platform_name="windows")
    assert isinstance(Session(config=Config(platform="windows")).platform, MemoryPlatform)


def test_exec_releases_on_success(monkeypatch):
    p = MemoryPlatform()
    monkeypatch.setattr("scubadive.cli.get_platform", lambda name: p)
    assert main(["exec", "--platform", "memory", "down left"]) == 0
    assert [e[0] for e in p.events] == ["mouse_down", "mouse_up"]


def test_checked_in_config_is_offline_and_matches_the_literal_rehearsal(capsys, tmp_path):
    from pathlib import Path

    config = Path(__file__).resolve().parents[2] / "examples/config.toml"
    cfg = Config.load(config)
    assert cfg.model().provider == "echo"
    assert cfg.model("local").provider == "openai-compatible"
    args = ["--config", str(config)]
    record = tmp_path / "example.jsonl"
    assert main([*args, "run", "--record", str(record), "rehearse"]) == 0
    capsys.readouterr()
    assert main([*args, "exec", r"circle 80,60,12 red\nclick 80,60\nclick 80,60"]) == 0
    details = [json.loads(line.split("\t", 2)[2]) for line in capsys.readouterr().out.splitlines()]
    assert [d["effect"] for d in details] == ["local", "dismissed", "dispatched"]
    assert all(d["evidence"] == "simulated" for d in details)
    assert [json.loads(line)["effect"] for line in record.read_text().splitlines()] == [d["effect"] for d in details]


def test_platform_inventory_cannot_report_simulated_display_as_real(capsys):
    assert main(["platforms"]) == 0
    output = capsys.readouterr().out
    assert "not tested" in output and "displays=1" not in output


def test_echo_demo_id_cannot_silently_route_to_another_provider(tmp_path, monkeypatch):
    cfg = tmp_path / "example.toml"
    cfg.write_text('[[models]]\nid="echo"\nprovider="command"\n')
    monkeypatch.setattr("scubadive.models.CommandModel.complete", lambda *a: pytest.fail("unexpected provider"))
    assert main(["--config", str(cfg), "run", "--model", "echo", "demo"]) == 1
