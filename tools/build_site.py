#!/usr/bin/env python3
"""Build the project site under site/dist from the repository.

Everything shown on the site is read from the repository: module inventory and
line counts from scubadive/, limits and events from the package, desktop walkthroughs
from scripted commands on MemoryPlatform and an illustrated editor, and wiki pages
from llm-wiki/. Deterministic output: no timestamps, sorted where needed.
"""

from __future__ import annotations

import argparse
import ast
import html
import json
import posixpath
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scubadive import commands as cmd_mod
from scubadive.commands import parse_reply
from scubadive.config import Config
from scubadive.drawings import MAX_CANVASES
from scubadive.executor import DesktopExecutor
from scubadive.geometry import SPEED_PRESETS
from scubadive.platforms.base import MemoryPlatform
from scubadive.protocol import CLIENT_EVENTS, MAX_EVENT_BYTES, SERVER_EVENTS
from scubadive.records import receipt

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
ASSETS = SITE / "assets"
DIST = SITE / "dist"
WIKI = ROOT / "llm-wiki"
REPO_URL = "https://github.com/scubamount/scubadive"
BLOB_URL = REPO_URL + "/blob/main/"
SITE_URL = "https://scubamount.github.io/scubadive/"
OG_IMAGE_URL = SITE_URL + "assets/og-card.png"
OG_IMAGE_ALT = "Give your AI a desktop. Scubadive highlights Export in an illustrated report editor."

ROLE_OVERRIDES = {
    "scubadive/__init__.py": "Public exports and package version",
    "scubadive/__main__.py": "python -m scubadive entry",
    "scubadive/cli.py": "Argument parser and subcommands",
    "scubadive/commands.py": "Command dataclass, parser, validator, and reply splitter",
    "scubadive/config.py": "Config and ModelSpec dataclasses with TOML/JSON loading",
    "scubadive/drawings.py": "Glass drawing nodes, canvases, ink strokes, and dismissal",
    "scubadive/executor.py": "DesktopExecutor: dispatch, hold state, timing, confirmation",
    "scubadive/geometry.py": "Picture, colors, coordinates, speeds, and identifiers",
    "scubadive/models.py": "Echo, OpenAI-compatible, command, and script providers",
    "scubadive/prompts.py": "System prompt carrying the command-language contract",
    "scubadive/protocol.py": "Scubadive v1 event tuples, 65,536-byte frames, decoder",
    "scubadive/server.py": "Threaded HTTP engine over Session",
    "scubadive/session.py": "Model replies, command execution and optional vision",
    "scubadive/store.py": "SQLite task store with locked public methods",
    "scubadive/codec.py": "PCM/Opus checks, Annex B parsing, frame-token estimate",
    "scubadive/platforms/__init__.py": "Platform detection and factory",
    "scubadive/platforms/base.py": "Platform protocol, capabilities, MemoryPlatform",
    "scubadive/platforms/macos.py": "Quartz input, screencapture PNGs and AppKit image clipboard",
    "scubadive/platforms/linux.py": "ydotool and grim on Wayland, xdotool on X11",
    "scubadive/platforms/wsl.py": "PowerShell and User32 interop",
    "scubadive/platforms/windows.py": "Windows capability profile over the WSL backend",
}

GRAMMAR = [
    (
        "pointer",
        "Pointer",
        "Coordinates use picture points, including in rehearsal. Relative moves require an explicit sign.",
        [
            (
                "move X,Y [SPEED]",
                "Absolute coordinates; SPEED is deliberate, balanced, fast, or a rate >= 1 pt/s",
            ),
            ("move +DX,-DY [SPEED]", "Relative offset from the current pointer"),
            (
                "click [left|right|middle] [single|double|triple] [X,Y]",
                "Optional point moves first; a plain left click dismisses the annotation under the pointer",
            ),
            (
                "drag X1,Y1 X2,Y2 [left|right|middle] [SPEED]",
                "Press, move through the path, release",
            ),
            ("scroll scrollDY[,scrollDX]", "Integer pixel deltas"),
            ("down [left|right|middle]", "Press and hold a mouse button"),
            (
                "up [left|right|middle] [X,Y]",
                "Release a held button, optionally moving first",
            ),
        ],
    ),
    (
        "keyboard",
        "Keyboard",
        "Keys and modifiers stay held across commands until release clears them.",
        [
            (
                "press KEY [MILLISECONDS]",
                "Tap a key or a +-joined combo such as command+c",
            ),
            ("hold KEY", "Hold a key or modifier"),
            (
                "release",
                "Clear every held key, modifier, and mouse button; takes no arguments",
            ),
            ("text TEXT", "Type literal text; requires no held keys or modifiers"),
            ("hotkey KEY|SYMBOLIC", "Key combo. Native adapters reject symbolic hotkeys."),
            ("symbolic SYMBOLIC", "Requires symbolic hotkey support on the platform"),
        ],
    ),
    (
        "drawings",
        "Drawings",
        "Annotations live in Scubadive, not in an OS overlay. Colors accept names, #RRGGBB, or #RRGGBBAA.",
        [
            (
                "platter X1,Y1,X2,Y2 [tint COLOR] [radius N] [id NAME]",
                "Translucent annotation in picture points",
            ),
            (
                "rect X1,Y1,X2,Y2 [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]",
                "Nonempty top-left to bottom-right rectangle",
            ),
            (
                "line X1,Y1,X2,Y2 [COLOR] [stroke COLOR] [width N] [id NAME]",
                "Two distinct endpoints",
            ),
            (
                "polyline X1,Y1 X2,Y2 ... [width N] [id NAME]",
                "Connected stroke through points",
            ),
            (
                "circle CX,CY,R [COLOR] [fill COLOR] [stroke COLOR] [width N] [id NAME]",
                "Radius must fit inside the picture",
            ),
            (
                "arc CX,CY,R,START,END [COLOR] [stroke COLOR] [width N] [id NAME]",
                "Angles in degrees; radius must fit inside the picture",
            ),
            (
                'label X,Y [COLOR] [style STYLE | size N] [font "NAME"] [emphasized] [id NAME] : TEXT',
                "Text annotation with AppKit text styles",
            ),
        ],
    ),
    (
        "ink",
        "Ink",
        "A separate ink layer per canvas. Tool sizes run from @1 to @10000.",
        [
            ("pen2..pen7 [COLOR] [SIZE|@N] down|move|up X,Y ...", "Marker pens"),
            ("text1 [COLOR] [SIZE] X,Y:TEXT", "Only text1 accepts text"),
            (
                "eraser move X,Y ...",
                "Erase strokes whose points fall near the eraser path",
            ),
            (
                "selection copy | cut | paste [X,Y]",
                "Duplicate, remove, or paste selected strokes",
            ),
            (
                "bg on [COLOR] | bg off | bg move|down|up [X,Y]",
                "Text background controls",
            ),
            ("clearAnnotations", "Clear desktop drawings and ink"),
        ],
    ),
    (
        "timing",
        "Timing",
        "Timing waits on the platform clock; confirmation is a local Mac review click.",
        [
            ("sleep", "No-op"),
            (
                "sleepMILLISECONDS",
                "sleep250, sleep 250, and sleepMilliseconds 250 all work",
            ),
            (
                "wait TIMESTAMP",
                "Sleep until a finite, nonnegative monotonic timestamp in seconds",
            ),
            (
                "confirm MILLISECONDS X,Y",
                "Local Mac review click; a later click confirms after the deadline",
            ),
            ("confirm cancel", "Dismiss a pending confirmation"),
        ],
    ),
    (
        "screens",
        "Screens & session",
        "Screenshots, canvas listing, task state, and session control.",
        [
            ("screenshot", "Capture the display"),
            ("screenshotToClipboard", "Requires an adapter with image clipboard support"),
            ("screenshotRegion X1,Y1,X2,Y2", "Capture a region"),
            (
                "screenshotRegionToClipboard X1,Y1,X2,Y2",
                "Requires an adapter with image clipboard support",
            ),
            ("canvas.list", "List up to 32 attached canvases"),
            ("task activate|dismiss|finish TASK_ID [reason]", "Update task state"),
            ("hangup | stop", "End the session"),
            ("inspect", "Report pointer, holds, and drawing count"),
        ],
    ),
]


# Repository facts


def count_test_functions() -> int:
    total = 0
    for path in sorted((ROOT / "scubadive" / "tests").glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef)
            ) and node.name.startswith("test_"):
                total += 1
    return total


def module_inventory() -> tuple[list[dict[str, Any]], int, int]:
    modules: list[dict[str, Any]] = []
    pkg_lines = 0
    test_lines = 0
    for path in sorted((ROOT / "scubadive").rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        lines = len(text.splitlines())
        if "tests" in path.parts:
            test_lines += lines
            continue
        pkg_lines += lines
        tree = ast.parse(text)
        doc = ast.get_docstring(tree) or ""
        role = ROLE_OVERRIDES.get(rel) or (doc.splitlines()[0] if doc else "")
        modules.append({"path": rel, "role": role, "lines": lines})
    modules.sort(key=lambda m: (-m["lines"], m["path"]))
    return modules, pkg_lines, test_lines


def evidence_facts() -> tuple[int, str]:
    files = [p for p in (ROOT / "rea-evidence").rglob("*") if p.is_file()]
    size = sum(p.stat().st_size for p in files)
    return len(files), f"{size / (1024 * 1024):.1f} MiB"


def parse_python_requirement() -> str:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'requires-python\s*=\s*"([^"]+)"', text)
    return m.group(1).lstrip(">=") if m else "3.11+"


# The script drives MemoryPlatform. The editor and its folder exist only in this demo.
EXPORT = ("export", "Open File and highlight Export.", "click 92,60")
PDF = ("pdf", "Choose PDF as the export format.", "click 126,165\nclick 296,165")
NAME = ("name", "Name the file Reef survey.pdf.", "text Reef survey")
FOLDER = "click 552,73"
BENCH_SCENARIOS = [
    ("automation", "Automation", "Export this report as a PDF and save it to Documents.", [
        ("file", "Find the File menu in the report editor.", "move 92,60"),
        EXPORT, PDF, NAME,
        ("saved", "Save the PDF to Documents.", "click 431,252"),
        ("documents", "Verified: Reef survey.pdf is in Documents.", FOLDER),
    ]),
    ("guide", "Visual assistance", "Show me where to insert a chart. Don’t change the report.", [
        ("toolbar", "Look at the toolbar above the report.", "rect 56,78,470,110 red"),
        ("chart", "Find the three vertical bars.", "circle 271,94,18 red"),
        ("hint", "That’s Insert chart. The report hasn’t changed.", "label 223,138 red : Insert chart"),
    ]),
    ("testing", "Software testing", "Check that cancelling an export leaves Documents empty.", [
        EXPORT, PDF, NAME,
        ("cancelled", "Cancel instead of saving the file.", "click 324,252"),
        ("empty", "Passed: Cancel left Documents empty.", FOLDER),
    ]),
]


def editor_state(events: list[tuple]) -> tuple[str, list[str]]:
    """Read the simulated app's state from received events, not the requested step."""
    view, name = "editor", ""
    files: list[str] = []
    for kind, *args in events:
        if kind == "type_text" and view == "pdf":
            name = args[0]
            view = "name"
        elif kind == "click":
            point = tuple(args[-2:])
            if point == (92, 60) and view == "editor":
                view = "export"
            elif point == (126, 165) and view == "export":
                view = "formats"
            elif point == (296, 165) and view == "formats":
                view = "pdf"
            elif point == (431, 252) and view == "name":
                files.append(name + ".pdf")
                view = "saved"
            elif point == (324, 252) and view == "name":
                view = "cancelled"
            elif point == (552, 73) and view in ("saved", "cancelled"):
                view = "documents" if files else "empty"
            else:
                raise ValueError(f"Unexpected click at {point} in {view}")
    return view, files


def build_bench() -> dict[str, Any]:
    scenarios = []
    for key, title, prompt, script in BENCH_SCENARIOS:
        platform = MemoryPlatform()
        executor = DesktopExecutor(platform)
        pic = platform.picture()
        steps = []
        for view, result, source in script:
            commands, error = parse_reply(source, pic)
            if error:
                raise ValueError(error)
            actions = []
            for command, response in zip(commands, executor.execute_reply(commands, pic), strict=True):
                if not response.ok:
                    raise ValueError(response.error)
                actions.append({"command": command.raw, "detail": response.detail,
                                "receipt": receipt(platform.name, response)})
            screen, files = editor_state(platform.events)
            expected = "editor" if key == "guide" or view == "file" else view
            if screen != expected or (files and files != ["Reef survey.pdf"]):
                raise ValueError(f"Unexpected demo state: {screen} {files}")
            pointer = platform.pointer()
            steps.append({"view": view, "result": result, "actions": actions,
                          "pointer": [pointer.x, pointer.y], "files": files})
        scenarios.append({"id": key, "title": title, "prompt": prompt, "steps": steps})
    return _rounded({"scenarios": scenarios})


def _rounded(value: Any) -> Any:
    """Round floats to 3 places so the site is byte-identical on every OS.
    Windows' libm differs from macOS and Linux in the last digits of log1p,
    which the move durations use."""
    if isinstance(value, float):
        return round(value, 3)
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_rounded(v) for v in value]
    return value


# Markdown renderer for the wiki and repo docs


def slugify(text: str) -> str:
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[*_~]", "", text)
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def split_table_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    cells: list[str] = []
    cur: list[str] = []
    in_code = False
    for ch in s:
        if ch == "`":
            in_code = not in_code
            cur.append(ch)
        elif ch == "|" and not in_code:
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    cells.append("".join(cur).strip())
    return cells


class LinkResolver:
    def __init__(self, manifest_pages: set[str]):
        self.manifest_pages = manifest_pages
        self._dist_files: set[str] = set()

    def map_target(self, url: str, src_rel: str, page_dir: str) -> tuple[str, bool]:
        """Return (href, external)."""
        if not url:
            return "", False
        if re.match(r"^[a-z][a-z0-9+.-]*:", url) or url.startswith("#"):
            external = url.startswith("http://") or url.startswith("https://")
            return url, external
        path, hashmark, anchor = url.partition("#")
        suffix = ("#" + anchor) if hashmark else ""
        src_dir = posixpath.dirname(src_rel)
        resolved = (
            posixpath.normpath(posixpath.join(src_dir, path)) if path else src_rel
        )
        name = posixpath.basename(resolved)
        if resolved.endswith(".md"):
            if resolved.startswith("llm-wiki/") and name in self.manifest_pages:
                target = f"wiki/{name[:-3]}.html"
            elif resolved == "docs/PROTOCOL.md":
                target = "docs/protocol.html"
            elif resolved == "docs/ARCHITECTURE.md":
                target = "docs/architecture.html"
            elif resolved == "FINDINGS.md":
                target = "findings.html"
            elif resolved == "README.md":
                target = "index.html"
            elif resolved == "DESIGN.md":
                target = BLOB_URL + "DESIGN.md"
                return target + suffix, True
            else:
                return BLOB_URL + resolved + suffix, True
            return posixpath.relpath(target, page_dir or ".") + suffix, False
        repo_file = ROOT / resolved
        if path and repo_file.exists():
            if resolved.startswith("site/dist/"):
                return posixpath.relpath(
                    resolved[len("site/dist/") :], page_dir or "."
                ), False
            return BLOB_URL + resolved + suffix, True
        if not page_dir:
            return url, False
        return url, False


def make_inline(
    resolver: LinkResolver, src_rel: str, page_dir: str, anchors: dict[str, str]
):
    def resolve_link(url: str) -> tuple[str, bool]:
        return resolver.map_target(url, src_rel, page_dir)

    def inline(text: str) -> str:
        escaped = html.escape(text, quote=False)
        tokens: list[str] = []

        def stash(fragment: str) -> str:
            tokens.append(fragment)
            return f"\x00{len(tokens) - 1}\x00"

        escaped = re.sub(
            r"`([^`]+)`",
            lambda m: stash(f"<code>{m.group(1)}</code>"),
            escaped,
        )

        def link_repl(m: re.Match[str]) -> str:
            label = m.group(1)
            raw_url = html.unescape(m.group(2))
            href, external = resolve_link(raw_url)
            attrs = f'href="{html.escape(href, quote=True)}"'
            if external:
                attrs += ' target="_blank" rel="noopener"'
            return f"<a {attrs}>{label}</a>"

        escaped = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link_repl, escaped)
        escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
        escaped = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", escaped)

        def restore(value: str) -> str:
            prev = None
            while prev != value:
                prev = value
                value = re.sub(
                    r"\x00(\d+)\x00", lambda m: tokens[int(m.group(1))], value
                )
            return value

        return restore(escaped)

    return inline


def render_markdown(
    text: str,
    src_rel: str,
    out_rel: str,
    resolver: LinkResolver,
    manifest_pages: set[str],
) -> tuple[str, list[tuple[int, str, str]]]:
    page_dir = posixpath.dirname(out_rel)
    inline = make_inline(resolver, src_rel, page_dir, {})
    lines = text.splitlines()
    out: list[str] = []
    toc: list[tuple[int, str, str]] = []
    anchors: dict[str, str] = {}
    i = 0

    def unique_slug(title: str) -> str:
        base = slugify(title)
        slug = base
        n = 2
        while slug in anchors:
            slug = f"{base}-{n}"
            n += 1
        anchors[slug] = title
        return slug

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            i += 1
            code_lines: list[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < len(lines):
                i += 1
            cls = f' class="language-{html.escape(lang)}"' if lang else ""
            out.append(
                f"<pre><code{cls}>{html.escape(chr(10).join(code_lines))}</code></pre>"
            )
            continue

        if not stripped:
            i += 1
            continue

        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            slug = unique_slug(title)
            out.append(f'<h{level} id="{slug}">{inline(title)}</h{level}>')
            if level in (2, 3):
                toc.append((level, slug, title))
            i += 1
            continue

        if re.match(r"^([-*_])\1{2,}\s*$", stripped):
            out.append("<hr>")
            i += 1
            continue

        if (
            stripped.startswith("|")
            and i + 1 < len(lines)
            and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1])
        ):
            header = split_table_row(lines[i])
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_table_row(lines[i]))
                i += 1
            parts = ['<div class="table-scroll"><table><thead><tr>']
            for cell in header:
                parts.append(f"<th>{inline(cell)}</th>")
            parts.append("</tr></thead><tbody>")
            for row in rows:
                parts.append("<tr>")
                for cell in row:
                    parts.append(f"<td>{inline(cell)}</td>")
                parts.append("</tr>")
            parts.append("</tbody></table></div>")
            out.append("".join(parts))
            continue

        if stripped.startswith(">"):
            quote: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            out.append(f"<blockquote><p>{inline(' '.join(quote))}</p></blockquote>")
            continue

        list_re = re.compile(r"^(\s*)([-*+]|\d+\.)\s+(.*)$")
        if list_re.match(line):
            block: list[str] = []
            while i < len(lines):
                cur = lines[i]
                if list_re.match(cur):
                    block.append(cur)
                    i += 1
                    continue
                if cur.strip() == "":
                    break
                if cur.startswith((" ", "\t")):
                    if block:
                        block[-1] = block[-1] + " " + cur.strip()
                    i += 1
                    continue
                break
            out.append(render_list(block, list_re, inline))
            continue

        para: list[str] = []
        while i < len(lines):
            cur = lines[i]
            s = cur.strip()
            if not s:
                break
            if s.startswith(("```", "#", "|", ">")):
                break
            if list_re.match(cur):
                break
            if re.match(r"^([-*_])\1{2,}\s*$", s):
                break
            para.append(s)
            i += 1
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")

    return "\n".join(out), toc


def render_list(block: list[str], list_re: re.Pattern[str], inline) -> str:
    roots: list[dict[str, Any]] = []
    stack: list[tuple[int, dict[str, Any]]] = []
    for line in block:
        m = list_re.match(line)
        if not m:
            if stack:
                stack[-1][1]["content"] += " " + line.strip()
            continue
        indent = len(m.group(1).expandtabs(4))
        tag = "ol" if m.group(2)[0].isdigit() else "ul"
        node = {"tag": tag, "content": m.group(3), "children": []}
        while stack and indent < stack[-1][0]:
            stack.pop()
        if not stack or indent > stack[-1][0]:
            if stack:
                stack[-1][1]["children"].append(node)
            else:
                roots.append(node)
            stack.append((indent, node))
        else:
            stack.pop()
            if stack:
                stack[-1][1]["children"].append(node)
            else:
                roots.append(node)
            stack.append((indent, node))

    def render(nodes: list[dict[str, Any]]) -> str:
        if not nodes:
            return ""
        tag = nodes[0]["tag"]
        parts = [f"<{tag}>"]
        for node in nodes:
            parts.append(
                f"<li>{inline(node['content'])}{render(node['children'])}</li>"
            )
        parts.append(f"</{tag}>")
        return "".join(parts)

    # Consecutive roots of different tags close into separate lists.
    html_parts: list[str] = []
    group: list[dict[str, Any]] = []
    for node in roots:
        if group and group[-1]["tag"] != node["tag"]:
            html_parts.append(render(group))
            group = []
        group.append(node)
    if group:
        html_parts.append(render(group))
    return "".join(html_parts)


# Page shells


FAVICON_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="26" height="26" aria-hidden="true"><path d="M4 10V4h6M22 4h6v6M28 22v6h-6M10 28H4v-6" fill="none" stroke="currentColor" stroke-width="2"/><path d="M16 8v16M8 16h16" stroke="currentColor" stroke-width="1.2" opacity=".5"/><rect x="12.5" y="12.5" width="7" height="7" fill="#FF6B45"/></svg>'

WIKI_GROUPS = [
    (
        "Guides",
        ["overview.md", "agent-guide.md", "architecture.md", "command-language.md"],
    ),
    ("Topics", ["models.md", "platforms.md", "recipes.md", "glossary.md"]),
    (
        "Reference",
        [
            "reference-cli.md",
            "reference-config.md",
            "reference-events.md",
            "reference-errors.md",
            "reference-schema.md",
            "reference-tests.md",
            "reference-symbols.md",
        ],
    ),
]

DOC_PAGES = [
    ("docs/protocol.html", "docs/PROTOCOL.md", "Protocol contract"),
    ("docs/architecture.html", "docs/ARCHITECTURE.md", "Architecture"),
    ("findings.html", "FINDINGS.md", "Reverse-engineering findings"),
]


def page_shell(
    *,
    title: str,
    description: str,
    body: str,
    out_rel: str,
    sidebar: str = "",
    body_class: str = "",
) -> str:
    root = "../" if "/" in out_rel else ""
    page_url = SITE_URL if out_rel == "index.html" else SITE_URL + out_rel
    surf = (
        '\n  <div class="surf" aria-hidden="true"><i class="back"></i><i class="mid"></i>'
        '<i class="front"></i><i class="foam"></i></div>'
        if body_class == "home"
        else ""
    )
    nav = f"""
<header class="site-header" id="top">
  <div class="container">
    <a class="wordmark" href="{root}index.html" aria-label="Scubadive home">{FAVICON_SVG}<span>Scubadive</span></a>
    <nav class="primary-nav" aria-label="Primary">
      <a href="{root}index.html#run">Run</a>
      <a href="{root}index.html#language">Language</a>
      <a href="{root}index.html#inside">Inside</a>
      <a href="{root}index.html#evidence">Evidence</a>
      <a href="{root}index.html#wiki">Wiki</a>
      <a href="{REPO_URL}" target="_blank" rel="noopener">GitHub</a>
    </nav>
    <button class="theme-toggle" id="theme-toggle" type="button" aria-pressed="false">Dark mode</button>
  </div>{surf}
</header>"""
    footer = f"""
<footer class="site-footer">
  <div class="container">
    <p>Scubadive is a clean-room Python desktop agent. MIT licensed.</p>
    <nav aria-label="Footer">
      <a href="{REPO_URL}" target="_blank" rel="noopener">Repository</a>
      <a href="{root}docs/protocol.html">Protocol</a>
      <a href="{root}findings.html">Findings</a>
      <a href="{root}index.html#wiki">Wiki</a>
      <a class="ascend" href="#top">Ascend to the surface ↑</a>
    </nav>
  </div>
</footer>"""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description, quote=True)}">
  <link rel="canonical" href="{html.escape(page_url, quote=True)}">
  <meta property="og:title" content="{html.escape(title, quote=True)}">
  <meta property="og:description" content="{html.escape(description, quote=True)}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{html.escape(page_url, quote=True)}">
  <meta property="og:site_name" content="Scubadive">
  <meta property="og:image" content="{OG_IMAGE_URL}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{html.escape(OG_IMAGE_ALT, quote=True)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{html.escape(title, quote=True)}">
  <meta name="twitter:description" content="{html.escape(description, quote=True)}">
  <meta name="twitter:image" content="{OG_IMAGE_URL}">
  <meta name="twitter:image:alt" content="{html.escape(OG_IMAGE_ALT, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="{root}assets/favicon.svg">
  <link rel="preload" href="{root}assets/fonts/instrument-sans.woff2" as="font" type="font/woff2" crossorigin>
  <script>
    try {{
      const pref = localStorage.getItem("scubadive-theme");
      if (pref === "night" || (!pref && matchMedia("(prefers-color-scheme: dark)").matches))
        document.documentElement.dataset.theme = "night";
    }} catch {{ /* The theme switch also works without storage. */ }}
  </script>
  <link rel="stylesheet" href="{root}assets/site.css">
</head>
<body class="{body_class}">
<a class="skip-link" href="#main">Skip to main content</a>
{nav}
{body}
{footer}
<script src="{root}assets/site.js" defer></script>
</body>
</html>
"""


def sidebar_html(out_rel: str, descriptions: dict[str, str]) -> str:
    page_dir = posixpath.dirname(out_rel)

    def link(target: str, label: str, desc: str = "") -> str:
        href = posixpath.relpath(target, page_dir or ".")
        current = ' aria-current="page"' if target == out_rel else ""
        sub = f'<span class="page-desc">{html.escape(desc)}</span>' if desc else ""
        return f'<li><a href="{href}"{current}>{html.escape(label)}{sub}</a></li>'

    parts = ['<nav class="wiki-sidebar" aria-label="Documentation">']
    for heading, pages in WIKI_GROUPS:
        parts.append(f"<h2>{html.escape(heading)}</h2><ul>")
        for page in pages:
            target = f"wiki/{page[:-3]}.html"
            parts.append(link(target, page[:-3], descriptions.get(page, "")))
        parts.append("</ul>")
    parts.append("<h2>Documents</h2><ul>")
    for target, src, label in DOC_PAGES:
        parts.append(link(target, label, src))
    parts.append("</ul>")
    parts.append(
        f"<h2>Site</h2><ul>{link('index.html', 'Home', 'Overview, desktop demos, and source facts')}</ul>"
    )
    parts.append("</nav>")
    return "".join(parts)


# Home page


def depth_tag(depth: int, label: str) -> str:
    return f'<p class="depth-tag"><span class="depth-value">{depth:02d} m</span><span>{html.escape(label)}</span></p>'


def figure(value: str, label: str) -> str:
    return f'<div class="figure"><span class="value">{html.escape(value)}</span><span class="label">{html.escape(label)}</span></div>'


def desktop_svg(prefix: str = "") -> str:
    source = (ROOT / "tools" / "desktop.svg").read_text(encoding="utf-8").strip()
    # Each inline editor needs its own paint servers and symbol references.
    return source.replace('id="', f'id="{prefix}').replace('href="#', f'href="#{prefix}').replace(
        'url(#', f'url(#{prefix}'
    )


WALKTHROUGH = [
    ("export", "Find Export.", "You want a PDF, but the editor has no API. The model finds the File menu on screen and opens it."),
    ("pdf", "Choose PDF.", "The model picks PDF from the export options. The dialog shows where the file will go: Documents."),
    ("name", "Name the report.", "Scubadive types “Reef survey”. The editor adds .pdf. In a live run, you review the Save click before it happens."),
    ("documents", "Check the folder.", "A click doesn’t prove a save. Open the simulated Documents folder and look for Reef survey.pdf."),
]


def build_walkthrough(trace: dict[str, Any]) -> str:
    steps = {s["view"]: s for s in trace["steps"]}
    beats = []
    for i, (view, title, text) in enumerate(WALKTHROUGH, 1):
        x, y = steps[view]["pointer"]
        beats.append(f"""<article class="story-beat" data-view="{view}" data-x="{x}" data-y="{y}">
          <div>{depth_tag(5, "Safety stop / Watch one export") if i == 1 else ""}
            <span class="folio">PDF export &nbsp; / &nbsp; {i:02d} of {len(WALKTHROUGH):02d}</span>
            <h3>{html.escape(title)}</h3>
            <p>{html.escape(text)}</p>{'<span class="scroll-hint">↓ &nbsp; Scroll to follow the export</span>' if i == 1 else ""}
          </div>
        </article>""")
    return f"""
<section id="walkthrough" tabindex="-1" data-depth="5" aria-labelledby="walkthrough-title">
  <h2 class="visually-hidden" id="walkthrough-title">Export a report as a PDF</h2>
  <div class="container story-grid">
    <figure class="story-stage">
      <div class="stage-art">
        <div class="viewport" data-view="export">{desktop_svg("story-")}</div>
      </div>
      <figcaption><span>Simulated desktop</span><a href="#run">Skip to setup ↓</a></figcaption>
    </figure>
    <div class="story-copy">{''.join(beats)}</div>
  </div>
</section>
"""


def build_index(
    *,
    modules: list[dict[str, Any]],
    pkg_lines: int,
    test_lines: int,
    tests: int,
    evidence_count: int,
    evidence_size: str,
    bench: dict[str, Any],
    manifest_pages: list[dict[str, Any]],
) -> str:
    python_req = parse_python_requirement()
    descriptions = {p["path"]: p["description"] for p in manifest_pages}
    bench_json = json.dumps(bench, separators=(",", ":")).replace("</", "<\\/")

    trace = bench["scenarios"][0]
    first = trace["steps"][0]
    tabs = "".join(
        f'<button type="button" role="tab" id="tab-{s["id"]}" data-scenario="{s["id"]}" '
        f'aria-controls="panel-bench" aria-selected="{str(i == 0).lower()}" '
        f'tabindex="{0 if i == 0 else -1}">{html.escape(s["title"])}</button>'
        for i, s in enumerate(bench["scenarios"])
    )
    hero = f"""
<main id="main">
<div class="depth-gauge" aria-hidden="true"><output>00 m</output><div class="scale"></div><div class="marker"></div><span class="gauge-ata">1.0 ata</span><span class="gauge-alert">Ascend slowly</span></div>
<section class="hero" data-depth="0">
  <div class="container hero-grid">
    <div class="hero-copy">
      {depth_tag(0, "Surface / open-source computer use")}
      <h1>Give your AI <br>a desktop<span class="mark">.</span></h1>
      <p>Scubadive lets your own AI model see your screen, operate applications and perform tasks using your mouse and keyboard.</p>
      <p class="tagline"><span>Run locally.</span><span>Choose your model.</span><span>Stay in control.</span></p>
      <div class="hero-actions">
        <a class="btn" href="#walkthrough"><svg width="13" height="14" viewBox="0 0 13 14" aria-hidden="true"><path d="M1 0 13 7 1 14Z" fill="currentColor"/></svg>Watch it work</a>
        <a class="btn btn--quiet" href="#run">Get started</a>
      </div>
    </div>
    <section class="bench" id="bench" aria-label="Simulated desktop">
      <div class="scenario-tabs" role="tablist" aria-label="Desktop scenarios">{tabs}</div>
      <div class="scenario-panel" id="panel-bench" role="tabpanel" aria-labelledby="tab-automation">
        <p id="request">{html.escape(trace["prompt"])}</p>
        <div class="viewport" data-view="file" id="demo-viewport">
          {desktop_svg()}
          <div class="bench-readout"><span>Simulated desktop</span><code id="bench-command">{html.escape(first["actions"][0]["command"])}</code></div>
        </div>
        <div class="step-info" role="status" aria-live="off" aria-atomic="true">
          <span id="bench-counter">Step 1 of {len(trace["steps"])}</span>
          <span id="bench-result">{html.escape(first["result"])}</span>
        </div>
        <div class="bench-controls">
          <button class="btn btn--accent btn--small" type="button" id="bench-play">Play</button>
          <button class="btn btn--quiet btn--small" type="button" id="bench-step">Next step</button>
          <button class="btn btn--quiet btn--small" type="button" id="bench-reset">Reset</button>
          <ol class="tape" id="bench-tape" aria-label="Jump to a step"></ol>
        </div>
        <script id="bench-data" type="application/json">{bench_json}</script>
        <noscript>Enable JavaScript to play the desktop examples.</noscript>
      </div>
    </section>
  </div>
</section>
"""

    # Language section
    grammar_tabs = []
    grammar_panels = []
    for idx, (key, label, blurb, rows) in enumerate(GRAMMAR):
        selected = idx == 0
        grammar_tabs.append(
            f'<button type="button" role="tab" id="g-tab-{key}" aria-controls="g-panel-{key}" aria-selected="{"true" if selected else "false"}"'
            + ("" if selected else ' tabindex="-1"')
            + f">{html.escape(label)}</button>"
        )
        items = "".join(
            f"<li><code>{html.escape(code)}</code><span>{html.escape(desc)}</span></li>"
            for code, desc in rows
        )
        grammar_panels.append(
            f'<div class="grammar-panel" id="g-panel-{key}" role="tabpanel" aria-labelledby="g-tab-{key}"{" hidden" if not selected else ""}>'
            f'<p>{html.escape(blurb)}</p><ul class="grammar-list">{items}</ul></div>'
        )
    limits = [
        (
            "Default command limit",
            f"{Config.max_command_bytes:,} bytes",
        ),
        ("Protocol frame", f"{MAX_EVENT_BYTES:,} bytes"),
        ("Canvas list", f"{MAX_CANVASES}"),
        ("Ink size", "@1 to @10000"),
        ("Max wait", f"{cmd_mod.MAX_WAIT_SECONDS:.0f} s"),
        (
            "Move presets",
            " / ".join(f"{int(v)}" for v in SPEED_PRESETS.values()) + " pt/s",
        ),
    ]
    limits_html = "".join(
        f"<div><dt>{html.escape(k)}</dt><dd>{html.escape(v)}</dd></div>"
        for k, v in limits
    )
    language = f"""
<section class="section" id="language" data-depth="18" aria-labelledby="language-title">
  <div class="container">
    <div class="section-head">
      <div>{depth_tag(18, "Command language")}<h2 id="language-title">One command per line.</h2></div>
      <p>The parser ignores blank lines, <code># </code> comments and code fences. If a line is invalid, <code>exec</code> rejects the batch before it runs.</p>
    </div>
    <div class="lang-grid">
      <div>
        <dl class="limits">{limits_html}</dl>
        <p class="grammar-note">These are syntax and reference limits. Support depends on the platform. Capture needs <code>--vision</code> and desktop input needs <code>--live</code>.</p>
      </div>
      <div>
        <div class="grammar-tabs" role="tablist" aria-label="Command groups">{"".join(grammar_tabs)}</div>
        {"".join(grammar_panels)}
      </div>
    </div>
  </div>
</section>
"""

    # Inside section
    longest = max((m["lines"] for m in modules), default=1) or 1
    module_rows = "".join(
        f"<tr><td>{html.escape(m['path'])}</td><td>{html.escape(m['role'])}</td>"
        f'<td><span class="lines"><i style="--w:{round(100 * m["lines"] / longest)}%"></i><b>{m["lines"]}</b></span></td></tr>'
        for m in modules
    )
    inside = f"""
<section class="section" id="inside" data-depth="25" aria-labelledby="inside-title">
  <div class="container">
    <div class="section-head">
      <div>{depth_tag(25, "Inside the loop")}<h2 id="inside-title">From a request to a result.</h2></div>
      <p>Use a vision model to work with apps that have no automation API. Scubadive translates its instructions into mouse and keyboard actions.</p>
    </div>
    <figure class="loop-figure">
      <ol>
        <li><strong>Ask</strong><span>Describe the task. With <code>--vision</code>, the model also receives a screenshot.</span></li>
        <li><strong>Plan</strong><span>Your model proposes a command, such as opening the File menu.</span></li>
        <li><strong>Review</strong><span>In <code>run --live</code>, approve the command in your terminal before Scubadive sends it.</span></li>
        <li><strong>Check</strong><span>Look for the result in the app. For a saved report, check the destination folder.</span></li>
      </ol>
      <figcaption>A click alone can’t confirm a save. The walkthrough checks a simulated folder, not your files.</figcaption>
      <p class="fixture-note">The X11 test types in a field on a virtual display, presses Submit and checks the value received by the button callback. <a href="{BLOB_URL}tools/smoke_x11.py">Read the separate X11 test</a></p>
    </figure>
    <div class="table-scroll">
      <table class="module-table">
        <thead><tr><th scope="col">Module</th><th scope="col">Role</th><th scope="col">Lines</th></tr></thead>
        <tbody>{module_rows}</tbody>
      </table>
    </div>
  </div>
</section>
"""

    # Evidence section
    identity_rows = [
        ("Original app", "Skydive.app inside ChatGPT.app/Contents/Resources"),
        ("Bundle ID", "com.openai.sky.dive"),
        ("Version", "26.1214.1002552 (build 1002552)"),
        ("Mach-O", "18.3 MB, arm64, Swift + AppKit/SwiftUI/Metal"),
        ("SHA-256", "1d88c39b3933e46e785f795099e91bcd0ac0dd39a18489d3a60d681844266493"),
        ("App group", "2DC432GLL2.com.openai.sky.Skydive"),
        (
            "Task store",
            "~/Library/Application Support/com.openai.sky.dive/Tasks/<account-hash>/primary.sqlite3",
        ),
    ]
    identity_html = "".join(
        f"<div><dt>{html.escape(k)}</dt><dd>{html.escape(v)}</dd></div>"
        for k, v in identity_rows
    )
    adapters = ("macos", "linux", "wsl", "windows")
    adapter_count = sum((ROOT / "scubadive/platforms" / f"{name}.py").exists() for name in adapters)
    figures = "".join(
        [
            figure(str(tests), "test functions in source"),
            figure(f"{pkg_lines:,}", "lines of Python in the package"),
            figure("0", "third-party packages needed for rehearsal"),
            figure(str(adapter_count), "OS adapters, plus the memory simulator"),
        ]
    )
    evidence = f"""
<section class="section" id="evidence" data-depth="32" aria-labelledby="evidence-title">
  <div class="container">
    <div class="section-head">
      <div>{depth_tag(32, "Evidence")}<h2 id="evidence-title">What the rebuild is based on.</h2></div>
      <p>The ledger identifies the original Mac app. The counts describe Scubadive’s Python source, not platform test results.</p>
    </div>
    <div class="evidence-grid">
      <div>
        <dl class="identity-ledger">{identity_html}</dl>
        <div class="evidence-link"><a class="btn" href="findings.html">Read the findings</a></div>
      </div>
      <div>
        <div class="evidence-figures">{figures}</div>
        <p class="evidence-meta">{evidence_count} evidence files, {html.escape(evidence_size)}, plus {test_lines:,} lines of tests. The reference protocol defines {len(CLIENT_EVENTS)} client events and {len(SERVER_EVENTS)} server events.</p>
      </div>
    </div>
  </div>
</section>
"""

    clone_cmd = f"git clone {REPO_URL}.git\ncd scubadive"
    actions = [action for step in trace["steps"] for action in step["actions"]]
    commands = r"\n".join(action["command"] for action in actions)
    exec_cmd = f"python3 -m scubadive exec --platform memory '{commands}'"
    outcomes = "".join(
        f'<li><code>{html.escape(step["command"])}</code>'
        f'<code>{step["receipt"]["effect"]} {step["receipt"]["evidence"]}</code></li>'
        for step in actions
    )
    run = f"""
<section class="section" id="run" data-depth="10" aria-labelledby="run-title">
  <div class="container">
    <div class="section-head">
      <div>{depth_tag(10, "First dive")}<h2 id="run-title">Get started.</h2></div>
      <p>Try the export commands with Python {html.escape(python_req)} or newer. This first run needs no model or desktop permissions. It simulates input only. It won’t create a PDF.</p>
    </div>
    <div class="run-grid">
      <ol class="run-index">
        <li><span class="step-num">01</span><a class="step-text" href="#checkout">Get the source</a></li>
        <li><span class="step-num">02</span><a class="step-text" href="#execute">Run in memory</a></li>
        <li><span class="step-num">03</span><a class="step-text" href="#compare">Check the result</a></li>
      </ol>
      <div class="run-steps">
        <div class="run-step" id="checkout">
          <h3>Get the source</h3>
          <div class="code-slab"><pre id="cmd-clone"><code>{html.escape(clone_cmd)}</code></pre><button class="copy-btn" type="button" data-copy="cmd-clone">Copy</button></div>
        </div>
        <div class="run-step" id="execute">
          <h3>Run in memory</h3>
          <p>The CLI turns each literal <code>\\n</code> into a line break.</p>
          <div class="code-slab"><pre id="cmd-exec"><code>{html.escape(exec_cmd)}</code></pre><button class="copy-btn" type="button" data-copy="cmd-exec">Copy</button></div>
        </div>
        <div class="run-step" id="compare">
          <h3>Check the result</h3>
          <p>Look for <code>dispatched simulated</code> on each line. The mouse and keyboard events stayed in memory.</p>
          <ol class="outcomes">{outcomes}</ol>
          <p>Next, <a href="wiki/models.html">connect your own model</a>. Use a local endpoint to keep screenshots on your machine. Screen capture and live input are separate choices.</p>
          <a href="wiki/reference-cli.html">CLI reference</a>
        </div>
      </div>
    </div>
  </div>
</section>
"""

    # Wiki section
    def wiki_group(title: str, pages: list[str]) -> str:
        items = []
        for page in pages:
            desc = descriptions.get(page, "")
            items.append(
                f'<li><a href="wiki/{page[:-3]}.html">{html.escape(page[:-3])}<span class="page-desc">{html.escape(desc)}</span></a></li>'
            )
        return f'<div class="wiki-group"><h3>{html.escape(title)}</h3><ul>{"".join(items)}</ul></div>'

    wiki = f"""
<section class="section" id="wiki" data-depth="40" aria-labelledby="wiki-title">
  <div class="container">
    <div class="section-head">
      <div>{depth_tag(40, "Logbook")}<h2 id="wiki-title">Guides and references.</h2></div>
      <p>Curated guides explain the contract; generated reference pages are rebuilt from source and checked in CI. The manifest records the byte size and SHA-256 of every page.</p>
    </div>
    <div class="wiki-grid">
      {wiki_group("Guides", WIKI_GROUPS[0][1])}
      {wiki_group("Topics", WIKI_GROUPS[1][1])}
      {wiki_group("Reference", WIKI_GROUPS[2][1])}
    </div>
  </div>
</section>
</main>
"""
    body = hero + build_walkthrough(trace) + run + language + inside + evidence + wiki
    return page_shell(
        title="Scubadive: Give your AI a desktop.",
        description="Use your own model to control desktop apps. Watch a simulated PDF export, get visual guidance or test a dialog. Then try the Python commands locally.",
        body=body,
        out_rel="index.html",
        body_class="home",
    )


# Build orchestration


def build_assets() -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for path in sorted(ASSETS.rglob("*")):
        if path.is_file():
            rel = path.relative_to(ASSETS).as_posix()
            files[f"assets/{rel}"] = path.read_bytes()
    return files


def build_site_outputs() -> dict[str, bytes]:
    manifest = json.loads((WIKI / "manifest.json").read_text(encoding="utf-8"))
    manifest_pages = manifest["pages"]
    manifest_set = {p["path"] for p in manifest_pages}
    descriptions = {p["path"]: p["description"] for p in manifest_pages}
    modules, pkg_lines, test_lines = module_inventory()
    tests = count_test_functions()
    evidence_count, evidence_size = evidence_facts()
    bench = build_bench()

    outputs: dict[str, bytes] = {}
    outputs.update(build_assets())

    index_html = build_index(
        modules=modules,
        pkg_lines=pkg_lines,
        test_lines=test_lines,
        tests=tests,
        evidence_count=evidence_count,
        evidence_size=evidence_size,
        bench=bench,
        manifest_pages=manifest_pages,
    )
    outputs["index.html"] = index_html.encode("utf-8")

    resolver = LinkResolver(manifest_set)

    # Wiki pages
    for page in [p["path"] for p in manifest_pages]:
        src_rel = f"llm-wiki/{page}"
        out_rel = f"wiki/{page[:-3]}.html"
        text = (ROOT / src_rel).read_text(encoding="utf-8")
        rendered, toc = render_markdown(text, src_rel, out_rel, resolver, manifest_set)
        title_line = next(
            (ln[2:].strip() for ln in text.splitlines() if ln.startswith("# ")),
            page[:-3],
        )
        body = f"""
<div class="container wiki-layout">
  {sidebar_html(out_rel, descriptions)}
  <article class="wiki-article">
    <p class="wiki-back"><a href="../index.html#wiki">Back to the wiki index</a></p>
    {rendered}
  </article>
</div>"""
        html_doc = page_shell(
            title=f"{re.sub(r'[*`]', '', title_line)} | Scubadive wiki",
            description=descriptions.get(page, "Scubadive LLM wiki page"),
            body=f'<main id="main">{body}</main>',
            out_rel=out_rel,
        )
        outputs[out_rel] = html_doc.encode("utf-8")

    # Repo docs
    for out_rel, src_rel, label in DOC_PAGES:
        text = (ROOT / src_rel).read_text(encoding="utf-8")
        rendered, _ = render_markdown(text, src_rel, out_rel, resolver, manifest_set)
        title_line = next(
            (ln[2:].strip() for ln in text.splitlines() if ln.startswith("# ")), label
        )
        back_href = posixpath.relpath("index.html", posixpath.dirname(out_rel) or ".")
        body = f"""
<div class="container wiki-layout">
  {sidebar_html(out_rel, descriptions)}
  <article class="wiki-article">
    <p class="wiki-back"><a href="{back_href}">Back to overview</a></p>
    {rendered}
  </article>
</div>"""
        html_doc = page_shell(
            title=f"{re.sub(r'[*`]', '', title_line)} | Scubadive",
            description=label,
            body=f'<main id="main">{body}</main>',
            out_rel=out_rel,
        )
        outputs[out_rel] = html_doc.encode("utf-8")

    return outputs


def first_difference(rel: str, target: Path, data: bytes) -> str:
    """Name the first line that differs, so a CI failure on another OS shows why."""
    if not target.exists():
        return f"{rel}: missing"
    old = target.read_bytes().decode("utf-8", "replace").splitlines()
    new = data.decode("utf-8", "replace").splitlines()
    for i, (a, b) in enumerate(zip(old, new), 1):
        if a != b:
            col = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            lo = max(0, col - 120)
            return (f"{rel}:{i}:{col}:\n  committed: ...{a[lo:col + 180]}\n"
                    f"  generated: ...{b[lo:col + 180]}")
    return f"{rel}: line count {len(old)} committed, {len(new)} generated"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    outputs = build_site_outputs()
    changed: list[str] = []
    for rel, data in sorted(outputs.items()):
        target = DIST / rel
        existing = target.read_bytes() if target.exists() else None
        if existing != data:
            changed.append(rel)
            if not args.check:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)

    if args.check:
        if changed:
            print(
                "site out of date; rebuild with tools/build_site.py:",
                ", ".join(changed),
                file=sys.stderr,
            )
            for rel in changed[:3]:
                print(first_difference(rel, DIST / rel, outputs[rel]), file=sys.stderr)
            return 1
        print(f"site up to date ({len(outputs)} files)")
        return 0
    print(
        f"wrote {len(changed)} updated file(s) into site/dist ({len(outputs)} total files)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
