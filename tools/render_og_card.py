#!/usr/bin/env python3
"""Render the 1200x630 Open Graph card into site/assets/og-card.png.

Requires Playwright with Chromium installed; the generated PNG is committed so
normal site builds and CI stay stdlib-only.
"""

from __future__ import annotations

import argparse
from pathlib import Path

if __package__:
    from .build_site import FAVICON_SVG, desktop_svg
else:
    from build_site import FAVICON_SVG, desktop_svg

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "tools" / "og_card.html"
OUTPUT = ROOT / "site" / "assets" / "og-card.png"


def main() -> int:
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", help="Path to an installed Chromium or Chrome executable")
    args = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.browser, headless=True)
        page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        page.goto(TEMPLATE.as_uri())
        page.locator("header span").evaluate("(el, icon) => el.insertAdjacentHTML('afterbegin', icon)", FAVICON_SVG)
        page.locator(".viewport").evaluate("(el, svg) => el.innerHTML = svg", desktop_svg())
        page.evaluate("document.fonts.ready")
        if not page.evaluate("""() =>
            document.documentElement.scrollWidth === 1200 &&
            document.documentElement.scrollHeight === 630 &&
            document.querySelector('.export-option').getBoundingClientRect().width > 0 &&
            document.querySelector('h1').getBoundingClientRect().height < 180 &&
            [...document.fonts].filter(f => f.status === 'loaded').length >= 3
        """):
            raise RuntimeError("Check card layout and local fonts before rendering")
        page.screenshot(path=str(OUTPUT), type="png")
        browser.close()
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
