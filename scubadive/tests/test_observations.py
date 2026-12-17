import base64
import json
import struct
import sys
import zlib
from typing import Any

import pytest

from scubadive import Config, MemoryPlatform, ModelSpec, Session, parse_commands
from scubadive.cli import main
from scubadive.executor import DesktopExecutor
from scubadive.geometry import Picture
from scubadive.models import ChatMessage, CommandModel
from scubadive.platforms.base import Screenshot
from scubadive.session import SessionError


def chunk(kind, data=b""):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png(value):
    header = struct.pack(">2I5B", 1, 1, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes([0, value]))) + chunk(b"IEND", b""))


class Frames(MemoryPlatform):
    def __init__(self):
        super().__init__(width=1, height=1)
        self.frames = []

    def screenshot(self, display_id=""):
        frame = Screenshot(self.picture(), png(len(self.frames)), "main")
        self.frames.append(frame)
        return frame


class Recorder:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.calls = []

    def complete(self, messages):
        self.calls.append(messages)
        return next(self.replies)


def test_text_only_never_captures_and_reports_result_even_across_requests():
    p = Frames()
    model = Recorder("inspect", "up left", "hangup")
    s = Session(model, platform=p)
    s.send("report", max_steps=2)
    s.send("finish")
    assert not p.frames
    assert "pointer" in model.calls[1][-1].content
    assert any("Mouse button is not held" in m.content for m in model.calls[2])
    assert "You see the user's screen" not in model.calls[0][0].content
    prompt = model.calls[0][0].content
    assert "picture pixels" not in prompt
    assert "picture points" in prompt and "PNG" in prompt


def test_model_sees_the_current_picture_size_after_resize():
    platform = MemoryPlatform(width=800, height=600)
    model = Recorder("inspect", "move 900,700")
    session = Session(model, platform=platform)
    try:
        session.send("inspect")
        platform.width, platform.height = 1024, 768
        result, = session.send("move to the new corner")
        assert result.ok
        assert "800 x 600 picture points" in model.calls[0][0].content
        assert "1024 x 768 picture points" in model.calls[1][0].content
    finally:
        session.close()


def test_visual_retry_gets_first_and_changed_image_failure_and_goal():
    p = Frames()
    model = Recorder("up left\nclick", "click 0,0")
    s = Session(model, platform=p, vision=True, config=Config(history_turns=1))
    results = s.send("press Apply", max_steps=2)
    assert [r.ok for r in results] == [False, False, True]
    assert [m[-1].image for m in model.calls] == [base64.b64encode(png(i)).decode() for i in (0, 1)]
    retry = model.calls[1]
    assert sum(bool(m.image) for m in retry) == 1
    assert "press Apply" in retry[-1].content
    assert "Mouse button is not held" in retry[-1].content and "skipped" in retry[-1].content
    assert sum(event[0] == "click" for event in p.events) == 1
    assert not any(m.image for m in s.history)
    assert base64.b64encode(png(0)).decode() not in json.dumps(s.store.history())


def test_cli_visual_rehearsal_reports_both_steps_without_input(monkeypatch, capsys, tmp_path):
    source = Frames()
    source.name = "linux"
    model = Recorder("up left", "click 0,0")
    spec = ModelSpec(id="fixture", provider="script", extra={"fn": model.complete})
    cfg = Config(default_model=spec.id, models=[spec])
    monkeypatch.setattr("scubadive.cli._default_config", lambda _: cfg)
    monkeypatch.setattr("scubadive.session.get_platform", lambda _: source)
    record = tmp_path / "run.jsonl"
    assert main(["run", "--vision", "--platform", "linux", "--steps", "2",
                 "--record", str(record), "press Apply"]) == 1
    out = capsys.readouterr()
    assert "full linux display" in out.err and "fixture" in out.err
    assert not source.events and len(source.frames) == 2
    assert [call[-1].image for call in model.calls] == [shot.as_base64() for shot in source.frames]
    assert "not held" in model.calls[1][-1].content and "press Apply" in model.calls[1][-1].content
    rows = [json.loads(line) for line in record.read_text().splitlines()]
    assert [(r["effect"], r["evidence"]) for r in rows] == [("failed", "none"), ("dispatched", "simulated")]


def test_visual_mode_refuses_an_empty_frame_before_first_request():
    model = Recorder("click")
    with pytest.raises(SessionError, match="PNG"):
        Session(model, platform=MemoryPlatform(), vision=True).send("go")
    assert not model.calls


def test_parser_feedback_on_retry_and_no_partial_dispatch():
    p = Frames()
    model = Recorder("click\nunknown", "inspect")
    s = Session(model, platform=p)
    s.send("go", max_steps=2)
    assert len(model.calls) == 2 and "Expected" in model.calls[1][-1].content
    assert not p.events


def test_command_model_receives_image_only_when_attached():
    model = CommandModel(ModelSpec(id="model", provider="command", command=[
        sys.executable, "-c", "import json,sys; print(json.dumps(json.load(sys.stdin)['messages']))",
    ]))
    messages = [ChatMessage("system", "guide"), ChatMessage("user", "task", "QUJD")]
    assert json.loads(model.complete(messages)) == [
        {"role": "system", "content": "guide"}, {"role": "user", "content": "task", "image": "QUJD"},
    ]


def test_region_is_cropped_at_source_and_clipboard_never_faked():
    class Cropped(Frames):
        def screenshot_region(self, region):
            assert region == (2, 3, 1, 1)
            return Screenshot(Picture(1, 1), png(7), "main")

    p = Cropped()
    p.width, p.height = 10, 10
    ex = DesktopExecutor(p, allow_capture=True)
    result = ex.execute_reply(parse_commands("screenshotRegion 2,3,3,4"))[0]
    assert result.ok and ex.screenshots[-1].png == png(7) and not p.frames
    result = ex.execute_reply(parse_commands("screenshotRegionToClipboard 2,3,3,4"))[0]
    assert not result.ok and "clipboard" in result.error.lower()
    assert not ex.execute_reply(parse_commands("screenshotRegion 0,0,12,1"))[0].ok


@pytest.mark.parametrize("command", [
    "screenshot 1,2,3,4", "screenshotToClipboard 1,2,3,4",
    "screenshotRegion 1.5,2,3,4", "screenshotRegionToClipboard 1,2,3,4.5",
])
def test_invalid_capture_scope_rejects_entire_literal_reply(command, monkeypatch, capsys):
    p = Frames()
    p.name, p.width, p.height = "linux", 10, 10
    monkeypatch.setattr("scubadive.cli.get_platform", lambda _: p)
    status = main(["exec", "--platform", "linux", "--live", "--vision", "move 2,2\n" + command])
    assert not p.events and not p.frames
    assert status == 1 and "screenshot" in capsys.readouterr().err.lower()


def test_indexed_png_requires_one_palette_before_pixel_data():
    header = chunk(b"IHDR", struct.pack(">2I5B", 1, 1, 8, 3, 0, 0, 0))
    palette = chunk(b"PLTE", bytes([20, 40, 60]))
    pixels = chunk(b"IDAT", zlib.compress(bytes([0, 0])))

    def check(body):
        frame = b"\x89PNG\r\n\x1a\n" + header + body + chunk(b"IEND")
        Screenshot(Picture(1, 1), frame).require_png()

    check(palette + pixels)
    for invalid in (pixels, pixels + palette, palette * 2 + pixels, header + palette + pixels,
                    chunk(b"PLTE", b"x") + pixels, chunk(b"ABCD") + palette + pixels,
                    palette + pixels + chunk(b"tEXt", b"a\0b") + chunk(b"IDAT")):
        with pytest.raises(ValueError, match="PNG"):
            check(invalid)


@pytest.mark.parametrize(("depth", "width", "entries", "valid", "invalid"), [
    (8, 1, 1, b"\x00\x00", b"\x00\x01"),
    (1, 3, 1, b"\x00\x1f", b"\x00\x3f"),  # Ignore padding, not the final pixel.
    (2, 3, 3, b"\x00\x9b", b"\x00\x9f"),
    (4, 3, 4, b"\x00\x12\x3f", b"\x00\x12\x4f"),
    (8, 2, 3, b"\x01\x02\xff", b"\x01\x02\x01"),  # Sub
    (8, 1, 3, b"\x00\x02\x02\xff", b"\x00\x02\x02\x01"),  # Up
    (8, 2, 3, b"\x00\x01\x02\x03\x02\xff", b"\x00\x01\x02\x03\x02\x01"),  # Average
    (8, 2, 3, b"\x00\x00\x01\x04\x02\xff", b"\x00\x00\x01\x04\x02\x01"),  # Paeth
])
def test_indexed_pixels_checked_before_model_call(depth, width, entries, valid, invalid):
    def frame(rows):
        height = len(rows) // (1 + (depth * width + 7) // 8)
        header = struct.pack(">2I5B", width, height, depth, 3, 0, 0, 0)
        pixels = zlib.compress(rows)
        data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"PLTE", bytes(3 * entries))
                + b"".join(chunk(b"IDAT", bytes([b])) for b in pixels) + chunk(b"IEND"))
        return base64.b64encode(data).decode()

    model = Recorder("inspect", "inspect")
    s = Session(model, platform=MemoryPlatform())
    try:
        s.send("valid", image=frame(valid))
        assert len(model.calls) == 1
        with pytest.raises(SessionError, match="PNG"):
            s.send("invalid", image=frame(invalid))
        assert len(model.calls) == 1
    finally:
        s.close()


def test_indexed_png_limits_partial_row_buffer():
    width = (1 << 20) + 1
    header = struct.pack(">2I5B", width, 1, 8, 3, 0, 0, 0)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"PLTE", bytes(3))
            + chunk(b"IDAT", zlib.compress(bytes(width + 1))) + chunk(b"IEND"))
    with pytest.raises(ValueError, match="PNG.*row"):
        Screenshot(Picture(width, 1), data).require_png()


def test_non_memory_capture_requires_opt_in_even_if_model_requests_it():
    p = Frames()
    p.name = "linux"
    result = DesktopExecutor(p).execute_reply(parse_commands("screenshot"))[0]
    assert not result.ok and not p.frames


def test_live_model_needs_review_and_stable_target():
    p = Frames()
    p.name = "linux"
    model = Recorder("click", "click", "click", "click\nclick")
    approvals = []

    def approve(command):
        approvals.append(command)
        if len(approvals) == 2:
            p.move_to(1, 0)
        return len(approvals) > 1

    with pytest.raises(SessionError, match="review"):
        Session(model, platform=p, live=True)
    s = Session(model, platform=p, live=True, review=approve)
    assert not s.send("decline")[0].ok
    assert not s.send("target changes")[0].ok
    assert s.send("accept")[0].ok
    assert not s.send("batch")[0].ok
    assert approvals == ["click"] * 3
    assert sum(e[0] == "click" for e in p.events) == 1


def test_bad_supplied_image_cannot_bypass_initial_observation():
    model = Recorder("inspect")
    s = Session(model, platform=Frames(), vision=True)
    with pytest.raises(SessionError, match="PNG"):
        s.send("look", image="not a screenshot")
    assert not model.calls


def test_corrupt_pixels_never_reach_the_model():
    broken = bytearray(png(7))
    broken[broken.index(b"IDAT") + 4] ^= 1
    model = Recorder("click")
    s = Session(model, platform=Frames(), vision=True)
    with pytest.raises(SessionError, match="PNG"):
        s.send("look", image=base64.b64encode(broken).decode())
    assert not model.calls


def test_review_rechecks_visual_target_before_dispatch():
    p = Frames()
    p.name = "linux"
    s = Session(Recorder("click"), platform=p, live=True, vision=True, review=lambda _: True)
    assert not s.send("click")[0].ok
    assert "changed" in s.last_error and not p.events


def test_live_approval_requires_an_explicit_yes_and_feedback_reports_effect():
    p = MemoryPlatform(name="linux")
    model = Recorder("click", "circle 80,60,12 red", "click 80,60", "inspect")
    choices: Any = iter(["no", True, True, True])
    s = Session(model, platform=p, live=True, review=lambda _: next(choices))
    assert not s.send("no")[0].ok and not p.events
    s.send("test", max_steps=3)
    assert "dismissed" in model.calls[-1][-1].content
    assert "click: dispatched" not in model.calls[-1][-1].content


def test_disabled_vision_cannot_be_overridden_by_external_executor():
    p = Frames()
    p.name = "linux"
    ex = DesktopExecutor(p, allow_capture=True)
    with pytest.raises(SessionError, match="vision"):
        Session(Recorder("screenshot"), executor=ex, review=lambda _: True, live=True)
    assert not p.frames
