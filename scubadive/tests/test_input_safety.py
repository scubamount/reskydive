import pytest

from scubadive import MemoryPlatform, ModelSpec, Session, parse_commands
from scubadive.executor import DesktopExecutor, ExecutorError


def test_stop_ends_batch_and_releases_every_hold():
    p = MemoryPlatform()
    ex = DesktopExecutor(p)
    results = ex.execute_reply(parse_commands("hold shift\ndown left\nstop\nclick"))
    assert results[2].ok and not results[3].ok and results[3].detail["skipped"]
    assert not any(e[0] == "click" for e in p.events)
    assert not p._buttons and not p._keys and not ex.any_held
    with pytest.raises(ExecutorError, match="stopped"):
        ex.execute(parse_commands("click")[0])


@pytest.mark.parametrize("error", [OSError, KeyboardInterrupt])
def test_failed_press_releases_temporary_and_preexisting_holds(error):
    class Fault(MemoryPlatform):
        def key_down(self, key, modifiers=None):
            super().key_down(key, modifiers)
            if key == "k":
                raise error("interrupted")

    p = Fault()
    ex = DesktopExecutor(p)
    cmds = parse_commands("down left\npress ctrl+k\nclick")
    if error is KeyboardInterrupt:
        with pytest.raises(KeyboardInterrupt):
            ex.execute_reply(cmds)
    else:
        results = ex.execute_reply(cmds)
        assert not results[1].ok and results[2].detail["skipped"]
    assert not p._keys and not p._buttons and not ex.any_held
    assert not any(e[0] == "click" for e in p.events)


def test_failed_release_remains_tracked_and_does_not_block_other_releases():
    class Fault(MemoryPlatform):
        def key_up(self, key, modifiers=None):
            raise OSError("not delivered")

    p = Fault()
    ex = DesktopExecutor(p)
    results = ex.execute_reply(parse_commands("hold shift\ndown left\nrelease\nclick"))
    assert not results[2].ok and "release" in results[2].error.lower()
    assert not p._buttons and ex.any_held and p._keys == {"shift"}
    assert results[3].detail["skipped"] and "were released" not in results[3].error


def test_parse_rejection_releases_previous_hold_without_dispatching_prefix():
    p = MemoryPlatform()
    s = Session(ModelSpec(id="e", provider="echo", extra={"replies": [
        "hold shift", "down left\nbogus\nup left",
    ]}), platform=p)
    assert s.send("first")[0].ok and p._keys == {"shift"}
    results = s.send("second")
    assert results[0].detail["skipped"] and not results[0].ok
    assert [e[0] for e in p.events] == ["key_down", "key_up"]
    assert not s.executor.any_held


def test_timed_press_waits_between_down_and_up_and_live_model_cannot_start_it():
    p = MemoryPlatform()
    ex = DesktopExecutor(p)
    assert ex.execute_reply(parse_commands("press k 40"))[0].ok
    assert p.events == [("key_down", "k", ()), ("sleep", 40), ("key_up", "k", ())]

    class Model:
        def complete(self, messages):
            return "press k 40"

    session = Session(Model(), platform=p, live=True, review=lambda _: True)
    assert not session.send("go")[0].ok
    assert session.record[0]["reason"] == "review_scope" and len(p.events) == 3


@pytest.mark.parametrize("commands", [
    "up 5,5", "down left\nup right 5,5", "down left\nclick 5,5",
    "down right\nclick right double 5,5",
])
def test_invalid_button_state_cannot_move_the_pointer(commands):
    p = MemoryPlatform()
    ex = DesktopExecutor(p)
    result = ex.execute_reply(parse_commands(commands))[-1]
    assert not result.ok and "held" in result.error
    assert not any(event[0] in ("move", "click") for event in p.events)
    assert not p._buttons and not ex.any_held


def test_valid_button_release_moves_before_lifting():
    p = MemoryPlatform()
    results = DesktopExecutor(p).execute_reply(parse_commands("down right\nup right 5,5"))
    assert all(result.ok for result in results)
    assert [event[0] for event in p.events] == ["mouse_down", "move", "mouse_up"]
    assert p.events[-1] == ("mouse_up", "right", 5, 5)


@pytest.mark.parametrize("prior", ["confirm 1 40,50", "hold shift", "down right"])
@pytest.mark.parametrize("during_review", [False, True])
def test_live_click_cannot_inherit_executor_state(prior, during_review):
    p = MemoryPlatform()
    now = [0.0]
    ex = DesktopExecutor(p, clock=lambda: now[0])

    def prime():
        assert ex.execute_reply(parse_commands(prior))[0].ok
        now[0] += 1

    def approve(command):
        if during_review:
            prime()
        return command == "click 1,2"

    if not during_review:
        prime()
    model = ModelSpec(id="m", provider="script", extra={"fn": lambda _: "click 1,2"})
    s = Session(model, executor=ex, live=True, review=approve)
    try:
        result, = s.send("click")
        assert not result.ok and s.record[0]["reason"] == "review_scope"
        assert not any(e[0] in ("move", "click") for e in p.events)
        assert ex.confirmation is None and not ex.any_held
    finally:
        s.close()


@pytest.mark.parametrize("action", ["press", "hold"])
@pytest.mark.parametrize("combo", ["ctrl+bogus", "shift+k"])
def test_unavailable_chord_never_sends_a_prefix(action, combo):
    p = MemoryPlatform()
    p.capabilities.key_names = ("ctrl", "k")
    p.capabilities.can_key_text = True
    ex = DesktopExecutor(p)
    result, = ex.execute_reply(parse_commands(f"{action} {combo}"))
    assert not result.ok and "unavailable" in result.error
    assert not p.events and not ex.any_held and not ex.stopped


@pytest.mark.parametrize("command", ["press ctrl+ctrl+k", "hold ctrl+ctrl+k", "press k+k"])
def test_duplicate_keys_are_rejected_before_any_dispatch(command):
    p = MemoryPlatform()
    result, = DesktopExecutor(p).execute_reply(parse_commands(command))
    assert not result.ok and not p.events


def test_result_sink_failure_stops_dispatch_and_releases_holds():
    def broken_sink(result):
        raise OSError("cannot record action")

    p = MemoryPlatform()
    ex = DesktopExecutor(p)
    with pytest.raises(OSError, match="cannot record"):
        ex.execute_reply(parse_commands("down left\ntext notRun"), on_result=broken_sink)
    assert not ex.any_held and [e[0] for e in p.events] == ["mouse_down", "mouse_up"]


def test_interrupted_release_attempts_remaining_inputs_before_propagating():
    class Fault(MemoryPlatform):
        def key_up(self, key, modifiers=None):
            raise KeyboardInterrupt

    p = Fault()
    ex = DesktopExecutor(p)
    ex.execute_reply(parse_commands("hold shift\ndown left"))
    with pytest.raises(KeyboardInterrupt):
        ex.release_all()
    assert not p._buttons and ex.stopped and ex.held_modifiers == ["shift"]


@pytest.mark.parametrize("command", ["click", "drag 10,10 20,20"])
def test_release_failure_preserves_original_error(command):
    class Denied(MemoryPlatform):
        def move_to(self, x, y, duration_ms=0):
            if self._buttons:
                raise OSError("Accessibility denied")
            super().move_to(x, y, duration_ms)

        def click(self, button="left", count=1):
            raise OSError("Accessibility denied")

        def mouse_up(self, button="left"):
            raise OSError("not lifted")

    result, = DesktopExecutor(Denied()).execute_reply(parse_commands(command))
    assert not result.ok and "Accessibility denied" in result.error and "release" in result.error


def test_multiclick_reaches_the_adapter_as_one_gesture():
    p = MemoryPlatform()
    ex = DesktopExecutor(p)
    result = ex.execute_reply(parse_commands("click double 7,6"))[0]
    assert result.ok and result.detail["count"] == 2
    assert [e for e in p.events if e[0] == "click"] == [("click", "left", 2, 7, 6)]


def test_interrupted_click_releases_partial_button_down():
    class Interrupted(MemoryPlatform):
        def click(self, button="left", count=1):
            self.mouse_down(button)
            raise KeyboardInterrupt

    p = Interrupted()
    ex = DesktopExecutor(p)
    with pytest.raises(KeyboardInterrupt):
        ex.execute_reply(parse_commands("click right"))
    assert not p._buttons and not ex.any_held


def test_close_and_model_exception_release_previous_hold():
    class Broken:
        def complete(self, messages):
            raise OSError("provider offline")

    p = MemoryPlatform()
    s = Session(ModelSpec(id="e", provider="echo", extra={"reply": "down left"}), platform=p)
    s.send("first")
    s.model = Broken()
    with pytest.raises(OSError, match="offline"):
        s.send("second")
    assert not p._buttons
    s.executor.execute_reply(parse_commands("hold shift"))
    s.close()
    s.close()
    assert not p._keys and s.stopped
