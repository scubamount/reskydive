import pytest

from scubadive.commands import parse_command
from scubadive.executor import DesktopExecutor, ExecutorError
from scubadive.geometry import Picture
from scubadive.platforms.base import MemoryPlatform

PIC = Picture(1920, 1080)


@pytest.fixture
def env():
    platform = MemoryPlatform()
    return platform, DesktopExecutor(platform)


def test_move_and_relative_move(env):
    platform, ex = env
    ex.execute(parse_command("move 100,200"), PIC)
    assert platform.pointer().x == 100 and platform.pointer().y == 200
    ex.execute(parse_command("move +10,-20"), PIC)
    assert platform.pointer().x == 110 and platform.pointer().y == 180
    assert platform.events[0][0] == "move"


def test_move_out_of_picture(env):
    platform, ex = env
    with pytest.raises(ExecutorError):
        ex.execute(parse_command("move 5000,10"), PIC)


def test_click_dismisses_annotation(env):
    platform, ex = env
    ex.execute(parse_command("platter 0,0,100,100"), PIC)
    ex.execute(parse_command("move 50,50"), PIC)
    res = ex.execute(parse_command("click"), PIC)
    assert res.detail.get("message") == "Dismissed annotation."
    assert ex.drawings.nodes == []
    assert ("click", "left", 1) not in [
        (e[0], e[1], e[2]) for e in platform.events if e[0] == "click"
    ]


def test_hold_release_state(env):
    platform, ex = env
    ex.execute(parse_command("hold shift"), PIC)
    assert ex.held_modifiers == ["shift"]
    with pytest.raises(ExecutorError, match="already held"):
        ex.execute(parse_command("hold shift"), PIC)
    ex.execute(parse_command("release"), PIC)
    assert ex.held_modifiers == []


def test_mouse_button_hold_errors(env):
    platform, ex = env
    ex.execute(parse_command("down left"), PIC)
    with pytest.raises(ExecutorError, match="Mouse button is already held."):
        ex.execute(parse_command("down left"), PIC)
    ex.execute(parse_command("release"), PIC)
    with pytest.raises(ExecutorError, match="Mouse button is not held."):
        ex.execute(parse_command("up left"), PIC)


def test_press_rejects_held_modifier(env):
    platform, ex = env
    ex.execute(parse_command("hold command"), PIC)
    with pytest.raises(ExecutorError, match="already held"):
        ex.execute(parse_command("press command+c"), PIC)


def test_text_requires_release(env):
    platform, ex = env
    ex.execute(parse_command("hold a"), PIC)
    with pytest.raises(ExecutorError, match="Use release before text"):
        ex.execute(parse_command("text hello"), PIC)
    ex.execute(parse_command("release"), PIC)
    ex.execute(parse_command("text hello"), PIC)
    assert ("type_text", "hello") in platform.events


def test_symbolic_hotkey(env):
    platform, ex = env
    ex.execute(parse_command("symbolic spotlight"), PIC)
    assert ("symbolic_hotkey", "spotlight") in platform.events
    ex.symbolic_hotkeys_enabled = False
    with pytest.raises(ExecutorError, match="Symbolic hotkeys are disabled"):
        ex.execute(parse_command("symbolic spotlight"), PIC)


def test_confirm_requires_local(env):
    platform, ex = env
    ex.execute(parse_command("confirm 500 10,20"), PIC)
    assert ex.confirmation is not None
    res = ex.execute(parse_command("confirm cancel"), PIC)
    assert res.detail["cancelled"] is True
    ex.local_mac = False
    with pytest.raises(ExecutorError, match="requires the local Mac"):
        ex.execute(parse_command("confirm 500 10,20"), PIC)


def test_reply_skips_rest_on_error(env):
    platform, ex = env
    cmds = [
        parse_command("move 10,10"),
        parse_command("press command+c"),
        parse_command("hold command"),
        parse_command("move 20,20"),
    ]
    # hold command after press is fine; make an error with a second hold
    ex.execute(parse_command("hold shift"), PIC)
    results = ex.execute_reply(cmds, PIC)
    assert results[0].ok and results[1].ok and results[2].ok and results[3].ok
    ex.execute(parse_command("release"), PIC)
    cmds = [
        parse_command("hold shift"),
        parse_command("hold shift"),
        parse_command("click"),
    ]
    results = ex.execute_reply(cmds, PIC)
    assert [r.ok for r in results] == [True, False, False]
    assert "skipped" in results[2].detail
    assert ex.held_keys == [] and ex.held_modifiers == []


def test_drag(env):
    platform, ex = env
    ex.execute(parse_command("drag 10,10 100,100 left"), PIC)
    kinds = [e[0] for e in platform.events]
    assert "mouse_down" in kinds and "mouse_up" in kinds
    assert platform.pointer().x == 100 and platform.pointer().y == 100


def test_scroll(env):
    platform, ex = env
    ex.execute(parse_command("scroll -50,10"), PIC)
    assert ("scroll", -50, 10) in platform.events


def test_wait_and_sleep(env):
    platform, ex = env
    ex.clock = lambda: 100.0
    res = ex.execute(parse_command("wait 101.5"), PIC)
    assert res.detail["waited_ms"] == 1500.0
    ex.execute(parse_command("sleep 25"), PIC)
    assert ("sleep", 25.0) in platform.events


def test_screenshots(env):
    platform, ex = env
    ex.execute(parse_command("screenshot"), PIC)
    ex.execute(parse_command("screenshotRegion 0,0,10,10"), PIC)
    assert ex.screenshot_counter == 2


def test_clear_annotations(env):
    platform, ex = env
    ex.execute(parse_command("platter 0,0,100,100"), PIC)
    ex.execute(parse_command("pen2 down 10,10"), PIC)
    res = ex.execute(parse_command("clearAnnotations"), PIC)
    assert "User cleared desktop shapes" in res.detail["message"]
    assert ex.drawings.nodes == []


def test_drawing_and_ink(env):
    platform, ex = env
    ex.execute(parse_command("platter 10,10,100,100 id box"), PIC)
    ex.execute(parse_command("rect 0,0,50,50"), PIC)
    ex.execute(parse_command("pen2 red @6 down 10,10"), PIC)
    ex.execute(parse_command("pen2 up 20,20"), PIC)
    state = ex.drawings.ink["desktop"]
    assert len(state.strokes) == 1 and len(state.strokes[0].points) == 2
    assert len(ex.drawings.nodes) == 2


def test_drawing_id_conflict_across_canvas(env):
    platform, ex = env
    ex.execute(parse_command("platter 10,10,100,100 id box"), PIC)
    ex.drawings.add_canvas("c1")
    from scubadive.drawings import DrawingError

    with pytest.raises(DrawingError):
        ex.drawings.apply_command(parse_command("rect 0,0,10,10 id box"), "c1")


def test_hangup_sets_stopped(env):
    platform, ex = env
    ex.execute(parse_command("hangup"), PIC)
    assert ex.stopped


def test_negative_relative_move():
    from scubadive.geometry import parse_coord_pair

    assert parse_coord_pair("-10,-5") == ("rel", -10.0, -5.0)
    platform, ex = env = (MemoryPlatform(), None)
    ex = DesktopExecutor(platform)
    ex.execute(parse_command("move 100,100"), PIC)
    ex.execute(parse_command("move -10,-20"), PIC)
    assert platform.pointer().x == 90 and platform.pointer().y == 80


def test_bare_sleep_is_noop():
    platform, ex = (MemoryPlatform(), None)
    ex = DesktopExecutor(platform)
    res = ex.execute(parse_command("sleep"), PIC)
    assert res.detail.get("noop") is True
    assert ("sleep", 0.0) not in platform.events
    ex.execute(parse_command("sleep250"), PIC)
    assert ("sleep", 250.0) in platform.events


def test_cursor_speed_preset():
    platform = MemoryPlatform()
    ex = DesktopExecutor(platform, cursor_speed="fast")
    res = ex.execute(parse_command("move 100,100"), PIC)
    assert res.detail["duration_ms"] == 0.0
    ex2 = DesktopExecutor(MemoryPlatform(), cursor_speed="deliberate")
    slow = ex2.execute(parse_command("move 600,0"), PIC)
    fast = ex2.execute(parse_command("move 600,0 fast"), PIC)
    assert slow.detail["duration_ms"] > fast.detail["duration_ms"] == 0.0


def test_confirmation_flow():
    platform = MemoryPlatform()
    now = [100.0]
    ex = DesktopExecutor(platform, clock=lambda: now[0])
    ex.execute(parse_command("confirm 500 50,60"), PIC)
    # click before the duration elapses is pending
    res = ex.execute(parse_command("click"), PIC)
    assert res.detail["confirmation"] == "pending"
    now[0] += 1.0
    res = ex.execute(parse_command("click double"), PIC)
    assert [e[:3] for e in platform.events if e[0] == "click"] == [("click", "left", 2)]
    assert res.detail["confirmation"] == "completed"
    assert (50, 60) == (res.detail["x"], res.detail["y"])
    assert ex.confirmation is None


@pytest.mark.parametrize("kind,count", [("double", 2), ("triple", 3)])
def test_click_forwards_count_once(env, kind, count):
    platform, ex = env
    ex.execute(parse_command(f"click {kind}"), PIC)
    assert [e[:3] for e in platform.events] == [("click", "left", count)]


def test_press_releases_modifiers_on_error():
    class BrokenKeyboard(MemoryPlatform):
        def key_down(self, key, modifiers=None):
            if key == "nosuchkey":
                raise ValueError("unknown key")
            super().key_down(key, modifiers)

    platform = BrokenKeyboard()
    ex = DesktopExecutor(platform)
    cmd = parse_command("press ctrl+nosuchkey")
    (result,) = ex.execute_reply([cmd], PIC)
    assert not result.ok and result.error == "unknown key"
    assert platform.events == [("key_down", "ctrl", ()), ("key_up", "ctrl", ())]
    with pytest.raises(ExecutorError, match="unknown key"):
        ex.execute(cmd, PIC)


def test_platform_error_releases_holds_and_skips_rest(env, monkeypatch):
    platform, ex = env

    def fail(dy, dx):
        raise OSError("device lost")

    monkeypatch.setattr(platform, "scroll", fail)
    commands = [parse_command(s) for s in ("down left", "scroll 1", "click")]
    held, failed, skipped = ex.execute_reply(commands, PIC)
    assert held.ok and not failed.ok and failed.error == "device lost"
    assert skipped.detail["skipped"] and not ex.any_held
    assert platform.events[-1][:2] == ("mouse_up", "left")


def test_press_releases_key_when_key_up_fails():
    class FlakyUp(MemoryPlatform):
        def key_up(self, key, modifiers=None):
            super().key_up(key, modifiers)
            if key == "a":
                raise OSError("device lost")

    platform = FlakyUp()
    results = DesktopExecutor(platform).execute_reply(
        [parse_command("press ctrl+a")], Picture(100, 100)
    )
    assert not results[0].ok
    ups = [e for e in platform.events if e[0] == "key_up"]
    assert [e[1] for e in ups] == ["a", "ctrl"]
