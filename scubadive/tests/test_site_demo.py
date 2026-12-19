import html
import json
import os
import re
import shlex
import struct
from pathlib import Path

import pytest

from scubadive.cli import main
from tools import build_site


def test_export_reaches_documents_only_after_save():
    data = build_site.build_bench()
    export, guide, check = data["scenarios"]
    assert [s["title"] for s in (export, guide, check)] == [
        "Automation", "Visual assistance", "Software testing"
    ]
    assert export["prompt"] == "Export this report as a PDF and save it to Documents."
    steps = export["steps"]
    assert [s["view"] for s in steps] == ["file", "export", "pdf", "name", "saved", "documents"]
    assert [s["files"] for s in steps] == [[], [], [], [], ["Reef survey.pdf"], ["Reef survey.pdf"]]
    assert steps[-1]["result"] == "Verified: Reef survey.pdf is in Documents."
    assert all(r["receipt"]["evidence"] == "simulated" for s in steps for r in s["actions"])


def test_visual_assistance_never_clicks_or_changes_the_report():
    guide = build_site.build_bench()["scenarios"][1]
    assert [s["view"] for s in guide["steps"]] == ["toolbar", "chart", "hint"]
    assert all(not s["files"] for s in guide["steps"])
    assert [r["receipt"]["action"] for s in guide["steps"] for r in s["actions"]] == [
        "rect", "circle", "label"
    ]


def test_cancel_checks_an_empty_folder_without_export():
    check = build_site.build_bench()["scenarios"][2]
    assert [s["view"] for s in check["steps"]] == ["export", "pdf", "name", "cancelled", "empty"]
    assert all(not s["files"] for s in check["steps"])
    assert check["steps"][-1]["result"] == "Passed: Cancel left Documents empty."


def test_setup_command_matches_replay(tmp_path, monkeypatch, capsys):
    page = build_site.build_site_outputs()["index.html"].decode()
    snippet = re.search(r'<pre id="cmd-exec"><code>(.*?)</code>', page)
    assert snippet
    args = shlex.split(html.unescape(snippet[1]))
    assert args == [
        "python3", "-m", "scubadive", "exec", "--platform", "memory",
        r"move 92,60\nclick 92,60\nclick 126,165\nclick 296,165\ntext Reef survey\nclick 431,252\nclick 552,73",
    ]
    config = tmp_path / "empty.toml"
    config.write_text("")
    monkeypatch.setenv("SCUBADIVE_CONFIG", str(config))
    assert main(args[3:]) == 0
    lines = capsys.readouterr().out.splitlines()
    match = re.search(r'<script id="bench-data"[^>]*>(.*?)</script>', page)
    assert match
    trace = json.loads(match[1])["scenarios"][0]
    actions = [r for s in trace["steps"] for r in s["actions"]]
    for line, action in zip(lines, actions, strict=True):
        status, command, detail = line.split("\t")
        row = action["receipt"]
        assert (status, command) == ("ok", action["command"])
        assert build_site._rounded(json.loads(detail)) == {
            **action["detail"], "effect": row["effect"], "evidence": row["evidence"]
        }
        assert f"{row['effect']} {row['evidence']}" in page
    assert '4</span><span class="label">OS adapters' in page


def test_share_card_uses_the_desktop_illustration():
    page = build_site.build_site_outputs()["index.html"].decode()
    assert build_site.desktop_svg() in page
    assert "Give your AI" in page and "Watch it work" in page and "Get started" in page
    assert "One lands" not in page
    png = (build_site.ASSETS / "og-card.png").read_bytes()
    assert struct.unpack(">II", png[16:24]) == (1200, 630)


@pytest.mark.parametrize("width,height", [(1280, 800), (390, 844), (320, 640)])
def test_replay_in_browser(width, height):
    playwright = pytest.importorskip("playwright.sync_api")
    base = "http://127.0.0.1/scubadive/"
    with playwright.sync_playwright() as p:
        chrome = os.environ.get("SCUBADIVE_TEST_BROWSER", p.chromium.executable_path)
        if not Path(chrome).is_file():
            pytest.skip("Install Playwright Chromium or set SCUBADIVE_TEST_BROWSER")
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        page = browser.new_page(viewport={"width": width, "height": height},
                                reduced_motion="reduce", color_scheme="light")
        errors = []
        page.on("pageerror", errors.append)
        page.route("**/*", lambda route: route.fulfill(
            path=build_site.DIST / route.request.url.removeprefix(base)
        ) if route.request.url.startswith(base) else route.abort())
        page.goto(base + "index.html")
        page.locator('.hero-actions a[href="#run"]').click()
        assert page.url.endswith("#run")
        assert page.locator("#run-title").evaluate("el => el.getBoundingClientRect().top < innerHeight")
        page.locator(".hero-actions a").first.click()
        assert page.url.endswith("#walkthrough")
        assert page.locator("#walkthrough").evaluate("el => Math.abs(el.getBoundingClientRect().top) < 2")
        story = page.get_by_role("region", name="Export a report as a PDF")
        assert story.get_by_role("heading", level=2).all_text_contents() == ["Export a report as a PDF"]
        assert story.get_by_role("heading", level=3).count() == 4
        stage = page.locator("#walkthrough .viewport")
        assert stage.evaluate("el => el.getBoundingClientRect().bottom <= innerHeight")
        for i, view in enumerate(("export", "pdf", "name", "documents")):
            page.locator(".story-beat").nth(i).evaluate("el => el.scrollIntoView({block:'end'})")
            page.wait_for_function("view => document.querySelector('#walkthrough .viewport').dataset.view === view",
                                   arg=view, timeout=1500)
        assert stage.locator(".file-row").is_visible()
        assert stage.evaluate("el => getComputedStyle(el).transform === 'none'")
        page.locator("#bench").evaluate("el => el.scrollIntoView({block:'center'})")
        step = page.locator("#bench-step")
        assert step.evaluate("el => el.getBoundingClientRect().top >= 0 && "
                             "el.getBoundingClientRect().bottom <= innerHeight")
        play = page.locator("#bench-play")
        assert page.locator("#bench-counter").inner_text() == "Step 1 of 6"
        assert play.inner_text() == "Play"
        assert page.locator("html").evaluate("el => getComputedStyle(el).scrollBehavior") == "auto"
        play.click()
        assert play.inner_text() == "Pause"
        assert play.evaluate("el => document.activeElement === el")
        page.keyboard.press("Enter")
        assert play.inner_text() == "Play"
        controls_y = step.evaluate("el => el.offsetTop")
        for selector in (".export-option", ".pdf-option", ".filename", ".saved-note", ".file-row"):
            step.click()
            assert page.locator("#bench").locator(selector).is_visible()
            assert step.evaluate("el => el.offsetTop") == controls_y
        assert "Verified: Reef survey.pdf" in page.locator("#bench-result").inner_text()
        assert page.locator("#bench .file-row").is_visible()
        page.locator("#bench-reset").click()
        assert page.locator("#bench-counter").inner_text() == "Step 0 of 6"
        assert page.locator("#bench .file-row").is_hidden()
        page.locator("#tab-automation").press("ArrowRight")
        page.locator("#bench-tape button").last.click()
        assert page.locator("#bench .chart-hint").is_visible()
        page.locator("#tab-guide").press("ArrowRight")
        page.locator("#bench-tape button").last.click()
        assert page.locator("#bench .empty-folder").is_visible()
        assert "Passed" in page.locator("#bench-result").inner_text()
        play.click()
        page.locator("#tab-testing").press("Home")
        assert play.inner_text() == "Play"
        assert page.locator("#bench .empty-folder").is_hidden()
        page.emulate_media(reduced_motion="no-preference")
        page.clock.install()
        play.click()
        page.clock.run_for(4900)
        assert page.locator("#bench .formats").is_visible()
        page.locator("#tab-guide").click()
        page.clock.run_for(3000)
        assert page.locator("#bench .tool-focus").is_visible()
        assert page.locator("#bench .save-dialog").is_hidden()
        page.locator("#tab-automation").click()
        play.click()
        page.clock.run_for(13000)
        assert play.inner_text() == "Pause" and page.locator("#bench .file-row").is_visible()
        page.emulate_media(reduced_motion="reduce")
        page.locator("#theme-toggle").click()
        assert page.locator("html").get_attribute("data-theme") == "night"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator("button:visible, a:visible").evaluate_all(
            "els => els.every(el => el.offsetHeight >= 44 && el.offsetWidth >= 44)"
        )
        if width < 600:
            rows = page.locator(".loop-figure li").all()
            assert len(rows) == 4
            first, second = rows[0].bounding_box(), rows[1].bounding_box()
            assert first and second and second["y"] > first["y"]
        page.locator('a[href="wiki/overview.html"]').first.click()
        page.locator('.primary-nav a[href="../index.html#run"]').click()
        assert page.url == base + "index.html#run"
        page.goto(base + "findings.html")
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors
        browser.close()


def test_walkthrough_and_hyperframes_share_export_frames():
    from tools.export_walkthrough import composition

    page = build_site.build_site_outputs()["index.html"].decode()
    frames = re.findall(r'<article class="story-beat" data-view="(\w+)"', page)
    assert frames == ["export", "pdf", "name", "documents"]
    assert 'href="#walkthrough"' in page
    assert len(set(re.findall(' id="([^"]+)"', page))) == len(re.findall(' id="([^"]+)"', page))
    film = composition()
    assert 'data-composition-id="scubadive"' in film
    assert re.findall(r'class="viewport" data-view="(\w+)"', film) == frames
    assert re.findall(r'class="clip" data-start="(\d+)"', film) == ["0", "3", "6", "9"]
    assert 'data-duration="12"' in film
    assert "data:font/woff2;base64," in film
    assert 'src="https:' not in film


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_autoplay_cycles_all_scenarios_without_stealing_focus(scheme):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as p:
        chrome = os.environ.get("SCUBADIVE_TEST_BROWSER", p.chromium.executable_path)
        if not Path(chrome).is_file():
            pytest.skip("Install Playwright Chromium or set SCUBADIVE_TEST_BROWSER")
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        page = browser.new_page(color_scheme=scheme, reduced_motion="no-preference")
        page.clock.install()
        page.goto((build_site.DIST / "index.html").as_uri())
        play = page.locator("#bench-play")
        assert play.inner_text() == "Pause"
        if scheme == "dark":
            assert page.locator("html").get_attribute("data-theme") == "night"
            assert page.locator("#bench .editor > rect").first.evaluate(
                "el => getComputedStyle(el).fill !== 'rgb(216, 205, 187)'"
            )
        assert page.locator(".step-info").get_attribute("aria-live") == "off"
        page.locator(".hero-actions a").first.focus()
        selected = page.locator('.scenario-tabs [aria-selected="true"]')
        for title, count in [("Automation", 6), ("Visual assistance", 3), ("Software testing", 5)]:
            assert selected.inner_text() == title
            page.clock.run_for(2400 * (count - 1))
            assert page.locator("#bench-counter").inner_text() == f"Step {count} of {count}"
            page.clock.run_for(3200)
        assert selected.inner_text() == "Automation"
        assert page.locator("#demo-viewport").get_attribute("data-view") == "file"
        assert page.locator(".hero-actions a").first.evaluate("el => el === document.activeElement")
        play.click()
        page.clock.run_for(7000)
        assert page.locator("#demo-viewport").get_attribute("data-view") == "file"
        assert page.locator(".step-info").get_attribute("aria-live") == "polite"
        play.click()
        page.emulate_media(reduced_motion="reduce")
        page.wait_for_function("document.getElementById('bench-play').textContent === 'Play'", timeout=1500)
        page.clock.run_for(4000)
        assert page.locator("#demo-viewport").get_attribute("data-view") == "file"
        browser.close()


def test_bench_data_has_no_platform_dependent_floats():
    # Windows' libm differs from macOS and Linux in the last digits of
    # log1p, so a raw float in the demo data made the generated site differ
    # on Windows CI. Every float in the bench must round to 3 places.
    floats = []

    def walk(value):
        if isinstance(value, float):
            floats.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(build_site.build_bench())
    assert floats
    assert [f for f in floats if round(f, 3) != f] == []
