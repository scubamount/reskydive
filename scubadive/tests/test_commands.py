import pytest

from scubadive.commands import (
    CommandError,
    parse_command,
    parse_commands,
    parse_reply,
    validate_command,
)
from scubadive.geometry import Picture, parse_color, parse_coord_pair, parse_speed

PIC = Picture(1920, 1080)


def test_move_absolute_and_relative():
    c = parse_command("move 100,200")
    assert (c.name, c.x, c.y, c.relative) == ("move", 100, 200, False)
    c = parse_command("move +10,-5 balanced")
    assert c.relative and (c.x, c.y) == (10, -5) and c.speed == 1200.0
    c = parse_command("move 100,200 600")
    assert c.speed == 600.0


def test_move_invalid_speed():
    with pytest.raises(CommandError):
        parse_command("move 10,10 0")
    with pytest.raises(CommandError):
        parse_command("move 10")
    with pytest.raises(CommandError):
        parse_command("move 1,2 0.5")


def test_click_variants():
    c = parse_command("click")
    assert c.name == "click" and c.button == "left" and c.count == 1
    c = parse_command("click right double 10,20")
    assert c.button == "right" and c.count == 2 and (c.x, c.y) == (10, 20)
    with pytest.raises(CommandError):
        parse_command("click sideways")


def test_scroll():
    c = parse_command("scroll -120")
    assert (c.scroll_dy, c.scroll_dx) == (-120, 0)
    c = parse_command("scroll 40,-10")
    assert (c.scroll_dy, c.scroll_dx) == (40, -10)
    with pytest.raises(CommandError):
        parse_command("scroll 1.5")
    with pytest.raises(CommandError):
        parse_command("scroll")


def test_drag():
    c = parse_command("drag 10,10 40,50 right")
    assert c.button == "right" and c.points == [(10, 10), (40, 50)]
    with pytest.raises(CommandError):
        parse_command("drag 10,10")


def test_press_hold_release():
    c = parse_command("press command+c 50")
    assert (
        c.name == "press"
        and c.key == "c"
        and c.modifiers == ["command"]
        and c.duration_ms == 50
    )
    c = parse_command("hold shift")
    assert c.name == "hold" and c.key == "shift"
    c = parse_command("hold left")
    assert c.name == "hold" and c.action == "mouse" and c.button == "left"
    c = parse_command("down right")
    assert c.name == "down" and c.button == "right"
    c = parse_command("release")
    assert c.name == "release"
    with pytest.raises(CommandError):
        parse_command("release all")


def test_text_preserves_raw():
    c = parse_command("text hello world")
    assert c.text == "hello world"
    c = parse_command('text "quoted text"')
    assert c.text == "quoted text"
    with pytest.raises(CommandError):
        parse_command("text")


def test_sleep_wait_confirm():
    c = parse_command("sleep 50")
    assert c.duration_ms == 50.0
    c = parse_command("sleepMilliseconds 250")
    assert c.duration_ms == 250.0
    c = parse_command("sleep250")
    assert c.duration_ms == 250.0
    c = parse_command("wait 1234.5")
    assert c.timestamp == 1234.5
    c = parse_command("confirm 500 100,200")
    assert c.duration_ms == 500 and (c.x, c.y) == (100, 200)
    c = parse_command("confirm cancel")
    assert c.cancel
    with pytest.raises(CommandError):
        parse_command("confirm 0 1,2")
    with pytest.raises(CommandError):
        parse_command("wait -1")


def test_sleep_is_not_sleep_seconds():
    # The prompt says `sleep` is a no-op; sleepMILLISECONDS carries duration.
    c = parse_command("sleep")
    assert c.name == "sleep" and c.duration_ms == 0.0


def test_screenshot_commands():
    assert parse_command("screenshot").name == "screenshot"
    assert parse_command("screenshotToClipboard").name == "screenshotToClipboard"
    c = parse_command("screenshotRegion 1,2,30,40")
    assert c.name == "screenshotRegion" and c.points == [(1, 2), (30, 40)]
    with pytest.raises(CommandError):
        parse_command("screenshotRegion 1,2,3")


def test_drawing_commands():
    c = parse_command("platter 10,10,100,80 tint red radius 8 id box")
    assert (
        c.name == "platter"
        and c.tint == "#FF0000FF"
        and c.radius == 8.0
        and c.id == "box"
    )
    c = parse_command("label 10,20 white style headline : Hello there")
    assert (
        c.color == "#FFFFFFFF"
        and c.style == "headline"
        and c.label_text == "Hello there"
    )
    c = parse_command("polyline 0,0 10,10 20,0 red width 2")
    assert len(c.points) == 3 and c.color == "#FF0000FF" and c.width == 2.0
    c = parse_command("circle 50,50,10 blue fill #112233")
    assert c.radius == 10 and c.color == "#0000FFFF" and c.fill == "#112233FF"
    c = parse_command("arc 50,50,20,0,90")
    assert c.start_angle == 0 and c.end_angle == 90
    c = parse_command("line 0,0,10,10")
    assert c.points == [(0, 0), (10, 10)]
    c = parse_command("rect 0,0,10,10")
    assert c.points == [(0, 0), (10, 10)]
    with pytest.raises(CommandError):
        parse_command("rect 10,10,0,0")
    with pytest.raises(CommandError):
        parse_command("circle 0,0,-1")


def test_ink_commands():
    c = parse_command("pen2 down 10,10")
    assert (
        c.name == "ink"
        and c.tool == "pen2"
        and c.action == "down"
        and c.ink_points == [(10, 10)]
    )
    c = parse_command("pen4 red @6 move 20,20")
    assert c.ink_color == "#FF0000FF" and c.ink_size == 6.0 and c.action == "move"
    c = parse_command("text1 red 16 10,10:Hello")
    assert c.tool == "text1" and c.ink_text == "Hello" and c.ink_size == 16.0
    c = parse_command("selection copy")
    assert c.tool == "selection" and c.action == "copy"
    c = parse_command("bg on red")
    assert c.tool == "bg" and c.action == "on" and c.ink_color == "#FF0000FF"


def test_task_hotkey_misc():
    c = parse_command("task activate task1")
    assert c.name == "task" and c.action == "activate" and c.task_id == "task1"
    c = parse_command("symbolic spotlight")
    assert c.name == "hotkey" and c.key == "spotlight"
    assert parse_command("hotkey command+space").name == "press"
    assert parse_command("clearAnnotations").name == "clearAnnotations"
    assert parse_command("annotations.clear").name == "clearAnnotations"
    assert parse_command("canvas.list").name == "canvasList"
    assert parse_command("hangup").name == "hangup"
    assert parse_command("inspect").name == "inspect"


def test_validate_picture():
    cmd = parse_command("move 2000,10")
    with pytest.raises(CommandError):
        validate_command(cmd, PIC)
    validate_command(parse_command("move +2000,10"), PIC)
    with pytest.raises(CommandError):
        validate_command(parse_command("circle 10,10,20"), PIC)


def test_parse_reply_stops_at_error():
    cmds, err = parse_reply("move 10,10\nbogus line\nclick")
    assert len(cmds) == 1 and err == "Expected a Scubadive app command."
    cmds, err = parse_reply("# comment\nmove 10,10\n```")
    assert err is None and len(cmds) == 1


def test_parse_commands_max_bytes():
    with pytest.raises(CommandError, match="^input exceeds 3-byte limit$"):
        parse_commands("move 1,1", max_bytes=3)
    assert parse_reply("move 1,1", max_bytes=3) == ([], "input exceeds 3-byte limit")
    with pytest.raises(CommandError, match="8192-byte limit"):
        parse_commands("move 1,1\n" * 1000, max_bytes=8192)
    cmds, err = parse_reply("move 1,1\n" * 1000)
    assert cmds == [] and err == "input exceeds 8192-byte limit"


@pytest.mark.parametrize("line", ["click a,b", "task finish", "move 1,1 fast extra", "hold shift junk", "stop click", "down left junk"])
def test_invalid_command_uses_normal_reply_error_path(line):
    with pytest.raises(CommandError):
        parse_commands(line)
    prefix, error = parse_reply("inspect\n" + line)
    assert error and [c.name for c in prefix] == ["inspect"]


def test_geometry_helpers():
    assert parse_color("#abcdef") == "#ABCDEFFF"
    assert parse_color("#abcdef12") == "#ABCDEF12"
    assert parse_color("red") == "#FF0000FF"
    with pytest.raises(ValueError):
        parse_color("notacolor")
    assert parse_coord_pair("+5,-3") == ("rel", 5.0, -3.0)
    assert parse_speed("fast") == 3000.0
