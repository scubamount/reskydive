"""Export the site's four scroll scenes as a standalone HyperFrames composition."""

from __future__ import annotations

import argparse
import base64
import html
from pathlib import Path

if __package__:
    from .build_site import ASSETS, WALKTHROUGH, build_bench, desktop_svg
else:
    from build_site import ASSETS, WALKTHROUGH, build_bench, desktop_svg

SECONDS = 3


def composition() -> str:
    steps = {s["view"]: s for s in build_bench()["scenarios"][0]["steps"]}
    css = (ASSETS / "site.css").read_text(encoding="utf-8")
    fonts = ASSETS / "fonts"
    for font in sorted(fonts.glob("*.woff2")):
        data = base64.b64encode(font.read_bytes()).decode("ascii")
        css = css.replace(f"fonts/{font.name}", f"data:font/woff2;base64,{data}")
    licenses = "\n".join(p.read_text(encoding="utf-8") for p in sorted(fonts.glob("*OFL.txt")))
    clips = []
    for i, (view, title, _) in enumerate(WALKTHROUGH):
        x, y = steps[view]["pointer"]
        clips.append(f'''<div id="shot-{i}" class="clip" data-start="{i * SECONDS}" data-duration="{SECONDS}"
          data-track-index="0" style="--x:{x}px;--y:{y}px;--start:{i * SECONDS}s">
          <div><span class="folio">Scubadive / {i+1:02d}</span><h1>{html.escape(title)}</h1>
          <p>Simulated desktop</p></div>
          <div class="viewport" data-view="{view}">{desktop_svg(f"shot{i}-")}</div>
        </div>''')
    return f'''<!doctype html>
<html lang="en" data-theme="night"><head><meta charset="utf-8">
<title>Scubadive / Export a report</title>
<style>
{css}
#film {{ position: relative; width: 1280px; height: 720px; background: var(--paper); }}
.clip {{ position: absolute; inset: 0; background: var(--paper); display: grid;
  grid-template-columns: 340px 780px; align-items: center; gap: 52px; padding: 54px;
  animation: reveal .38s ease-out both; }}
@keyframes reveal {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: none; }} }}
.clip h1 {{ font: 580 70px/1.03 var(--font-display); letter-spacing: -.04em; margin: 22px 0; }}
.clip p {{ color: var(--muted); font-size: 24px; }}
.clip .folio {{ font-size: 21px; }}
.clip .demo-cursor {{ transform: translate(var(--x), var(--y)); }}
.clip * {{ animation: none !important; transition: none !important; }}
html[data-preview] .clip {{ animation-delay: var(--start); }}
</style><script>
// A standalone browser has no player to apply the clips’ start offsets.
if (window === window.top) document.documentElement.dataset.preview = "";
</script></head>
<body><div id="film" data-composition-id="scubadive" data-start="0" data-duration="{len(clips) * SECONDS}"
    data-width="1280" data-height="720" data-no-timeline>
    {"".join(clips)}
</div><template id="font-licenses">{html.escape(licenses)}</template></body></html>'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New HTML file to open in HyperFrames")
    with parser.parse_args().output.open("x", encoding="utf-8") as output:
        output.write(composition())
