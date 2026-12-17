#!/usr/bin/env python3
"""Build the LLM wiki under llm-wiki/ from the scubadive package source.

The wiki has two kinds of pages:

* Curated pages (checked in by hand): overview.md, architecture.md,
  command-language.md, models.md, platforms.md, recipes.md, agent-guide.md,
  glossary.md
* Generated reference pages (rewritten by this script): reference-*.md,
  index.md and manifest.json.

The output is deterministic: no timestamps, sorted keys, paths relative to the
repository root. Run with ``--check`` to verify the checked-in wiki is current.
"""

from __future__ import annotations

import argparse
import ast
import dataclasses
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIKI = ROOT / "llm-wiki"
PKG = ROOT / "scubadive"

CURATED = [
    ("overview.md", "What the project is, how it is laid out, and how to run it."),
    ("agent-guide.md", "How an LLM/agent should read this wiki and use the package."),
    ("architecture.md", "Module map, data flow, and the session loop."),
    (
        "command-language.md",
        "The line-based desktop command language and its semantics.",
    ),
    ("models.md", "User-supplied model providers and how to configure or add one."),
    ("platforms.md", "Platform backends, capabilities, and platform dependencies."),
    ("recipes.md", "Copy-paste usage recipes for CLI, Python, HTTP, and models."),
    ("glossary.md", "Terms used across the codebase and findings."),
]

GENERATED = [
    (
        "reference-cli.md",
        "Auto-generated CLI command and option reference (from scubadive.cli).",
    ),
    ("reference-config.md", "Auto-generated Config / ModelSpec fields and defaults."),
    ("reference-events.md", "Auto-generated Scubadive v1 event vocabulary and limits."),
    (
        "reference-errors.md",
        "Auto-generated user-facing error strings with source locations.",
    ),
    (
        "reference-symbols.md",
        "Auto-generated module, class, and function index with docstrings.",
    ),
    ("reference-schema.md", "Auto-generated SQLite schema and TaskRecord fields."),
    ("reference-tests.md", "Auto-generated test inventory grouped by test module."),
]


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def module_files(include_tests: bool = False) -> list[Path]:
    files = sorted(PKG.rglob("*.py"))
    out = []
    for p in files:
        if "__pycache__" in p.parts:
            continue
        if not include_tests and "tests" in p.parts:
            continue
        out.append(p)
    return out


def parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _fmt_args(args: ast.arguments) -> str:
    return ast.unparse(args)


def _sig(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    returns = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    return f"({_fmt_args(node.args)}){returns}"


def _doc_first(node: ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    doc = ast.get_docstring(node) or ""
    return doc.strip().splitlines()[0].strip() if doc.strip() else ""


def build_reference_symbols() -> str:
    lines = [
        "# Reference: symbols",
        "",
        "Generated index of every module, class, and function in `scubadive/`",
        "(excluding tests). Signatures are shown in Python form. Line numbers",
        "refer to the source file at generation time.",
        "",
    ]
    for path in module_files():
        tree = parse(path)
        modname = ".".join(path.relative_to(ROOT).with_suffix("").parts)
        lines.append(f"## `{modname}`")
        lines.append("")
        lines.append(
            f"Source: `{rel(path)}` (module docstring: {_doc_first(tree) or 'none'})"
        )
        lines.append("")
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                bases = ", ".join(ast.unparse(b) for b in node.bases)
                head = f"### `class {node.name}`" + (f"({bases})" if bases else "")
                lines.append(head)
                lines.append("")
                lines.append(f"- Line {node.lineno}. {_doc_first(node)}".rstrip())
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if item.name.startswith("_") and item.name not in (
                            "__init__",
                            "__call__",
                        ):
                            continue
                        doc = _doc_first(item)
                        lines.append(
                            f"  - `{item.name}{_sig(item)}` (line {item.lineno})"
                            + (f": {doc}" if doc else "")
                        )
                lines.append("")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.startswith("_"):
                    continue
                doc = _doc_first(node)
                lines.append(
                    f"- `{node.name}{_sig(node)}` (line {node.lineno})"
                    + (f": {doc}" if doc else "")
                )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build_reference_errors() -> str:
    lines = [
        "# Reference: error strings",
        "",
        "Every string literal passed to `raise` in the package, grouped by",
        "module, with line numbers. These are the user-visible error strings",
        "that the executor, parser, drawing store, protocol, and model layers",
        "produce; tests assert many of them verbatim.",
        "",
    ]
    seen: set[str] = set()
    for path in module_files():
        tree = parse(path)
        modname = ".".join(path.relative_to(ROOT).with_suffix("").parts)
        entries: list[tuple[int, str]] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Raise) or node.exc is None:
                continue
            exc = node.exc
            text = None
            if isinstance(exc, ast.Call) and exc.args:
                arg = exc.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    text = arg.value
                elif isinstance(arg, ast.JoinedStr):
                    text = ast.unparse(arg).strip("f'\"")
                elif isinstance(arg, (ast.Name, ast.Attribute)):
                    # e.g. `raise CommandError(msg)` -> skip non-literal
                    text = None
            if text:
                entries.append((node.lineno, text))
        if entries:
            lines.append(f"## `{modname}`")
            lines.append("")
            for lineno, text in sorted(entries):
                key = f"{modname}:{lineno}:{text}"
                if key in seen:
                    continue
                seen.add(key)
                lines.append(f"- L{lineno}: `{text}`")
            lines.append("")
    lines += [
        "## Constant tables and limits",
        "",
        "| Constant | Value |",
        "| --- | --- |",
    ]
    from scubadive import commands, drawings, geometry, protocol

    for name, value in [
        ("geometry.SPEED_PRESETS", geometry.SPEED_PRESETS),
        ("commands.TEXT_STYLES", commands.TEXT_STYLES),
        ("commands.SYMBOLIC_HOTKEYS", commands.SYMBOLIC_HOTKEYS),
        ("commands.MOUSE_BUTTONS", commands.MOUSE_BUTTONS),
        ("commands.INK_TOOLS", commands.INK_TOOLS),
        ("drawings.MAX_CANVASES", drawings.MAX_CANVASES),
        ("protocol.MAX_EVENT_BYTES", protocol.MAX_EVENT_BYTES),
    ]:
        rendered = (
            ", ".join(str(v) for v in value)
            if not isinstance(value, (int, float))
            else str(value)
        )
        if len(rendered) > 400:
            rendered = rendered[:397] + "..."
        lines.append(f"| `{name}` | `{rendered}` |")
    lines.append("")
    return "\n".join(lines)


def build_reference_events() -> str:
    from scubadive import protocol

    lines = [
        "# Reference: wire events",
        "",
        "Scubadive v1 JSON event vocabulary from `scubadive.protocol`.",
        "These are reference names, not a list of HTTP server features.",
        "",
        f"- `MAX_EVENT_BYTES` = {protocol.MAX_EVENT_BYTES} bytes",
        "- Event shape: JSON object with string `type`; optional `event_id`, `observed_at_ntp_ms`.",
        "",
        "## Client -> engine (`CLIENT_EVENTS`)",
        "",
    ]
    for ev in protocol.CLIENT_EVENTS:
        lines.append(f"- `{ev}`")
    lines += ["", "## Engine -> client (`SERVER_EVENTS`)", ""]
    for ev in protocol.SERVER_EVENTS:
        lines.append(f"- `{ev}`")
    lines += [
        "",
        "## Error codes",
        "",
        "`oversized`, `invalid_json`, `invalid_event`, `unsupported_event`,",
        "`too_many_canvases`, `revision_conflict`, `task_state_conflict`,",
        "`execution_failed`, `rate_limit_exceeded`.",
        "",
        "## Helpers",
        "",
        "- `WireEvent(type, payload, event_id, observed_at_ntp_ms)`: `to_dict()`, `encode()`, `decode(data)`",
        "- `event`, `session_created`, `computer_commands`, `command_results`,",
        "  `input_text_append`, `tool_result_submit`, `telemetry_report`, `task_event`",
        "- `EventDecoder.decode_line(line, known_types)` collects `errors` and `unsupported`",
        "",
        "## Implementation notes",
        "",
        "- `WireEvent.decode` rejects payloads larger than 65,536 bytes with",
        '  `ProtocolError("oversized", "Scubadive event exceeds 65,536 bytes.")`.',
        "- Invalid JSON yields `invalid_json`; a JSON value without a string `type`",
        "  yields `invalid_event`.",
        "",
    ]
    return "\n".join(lines)


def build_reference_config() -> str:
    from scubadive.config import Config, ModelSpec

    DEFAULT_DATA_DIR = "~/.local/share/scubadive"

    def fmt_default(value) -> str:
        if value is dataclasses.MISSING:
            return "(required)"
        if isinstance(value, Path):
            return f"Path({value.as_posix()!r})"
        return repr(value)

    def fmt_field(f) -> str:
        if f.name == "data_dir":
            default = f"Path({DEFAULT_DATA_DIR!r})"
        else:
            default = fmt_default(
                f.default_factory()
                if f.default is dataclasses.MISSING
                and f.default_factory is not dataclasses.MISSING
                else f.default
            )
        typ = (
            f.type
            if isinstance(f.type, str)
            else getattr(f.type, "__name__", str(f.type))
        )
        return f"| `{f.name}` | `{typ}` | `{default}` |"

    lines = [
        "# Reference: configuration",
        "",
        "Dataclass fields and defaults from `scubadive.config`.",
        "",
        "## `ModelSpec`",
        "",
        "| Field | Type | Default |",
        "| --- | --- | --- |",
    ]
    for f in dataclasses.fields(ModelSpec):
        lines.append(fmt_field(f))
    lines += [
        "",
        "## `Config`",
        "",
        "| Field | Type | Default |",
        "| --- | --- | --- |",
    ]
    for f in dataclasses.fields(Config):
        lines.append(fmt_field(f))
    lines += [
        "",
        "## Environment variables",
        "",
        "| Variable | Effect |",
        "| --- | --- |",
        "| `SCUBADIVE_CONFIG` | Default config path when `--config` is not passed |",
        "| `SCUBADIVE_DATA_DIR` | Default data directory (contains `scubadive.sqlite3`) |",
        "| `SCUBADIVE_PLATFORM` | Override detection only. Does not enable native input or capture. |",
        "| `SCUBADIVE_MODEL_API_KEY` | Set for command models when an API key is configured |",
        "| `OPENAI_BASE_URL` | Fallback base URL for `openai-compatible` models |",
        "",
        f"Default data dir: `{DEFAULT_DATA_DIR}` (or `$SCUBADIVE_DATA_DIR` when set)",
        f"Store path: `{DEFAULT_DATA_DIR}/scubadive.sqlite3`",
        "",
        "## Loading",
        "",
        "- `Config.load(path)` reads `.json` or `.toml` (TOML via `tomllib`).",
        "- Missing `--config` and `SCUBADIVE_CONFIG` paths are errors. Only a missing implicit default uses `Config.default()`.",
        "- `exec` and `Session` cap the UTF-8 reply at the smaller of `max_command_bytes` and `max_reply_bytes`.",
        "- `max_picture_points`, `permanent_memory_words`, `words_per_note` and `notes_per_task` are not enforced quotas.",
        "- Default path: `$SCUBADIVE_CONFIG` or `~/.config/scubadive/config.toml`.",
        "- `Config.from_dict(data)` / `Config.to_dict()` round-trip.",
        "- `Config.model(id)` resolves a `ModelSpec`; with no models configured and",
        "  no id requested it returns an empty echo spec. CLI `run` requires explicit `--model echo` for the built-in demo.",
        "",
    ]
    return "\n".join(lines)


def build_reference_cli() -> str:
    from scubadive.cli import build_parser

    parser = build_parser()
    lines = [
        "# Reference: CLI",
        "",
        "Generated from `scubadive.cli.build_parser()`.",
        "",
        f"`{parser.prog}`: {parser.description}",
        "",
    ]
    sub_actions = [
        a.choices
        for a in parser._actions
        if isinstance(a.choices, dict)
    ]
    lines.append("## Global options")
    lines.append("")
    for a in parser._actions:
        if a.option_strings and not isinstance(a.choices, dict):
            lines.append(f"- `{'`, `'.join(a.option_strings)}`: {a.help or ''}")
    lines.append("")
    if sub_actions:
        choices = sub_actions[0]
        for name, sp in choices.items():
            lines.append(f"## `scubadive {name}`")
            lines.append("")
            if sp.description:
                lines.append(sp.description)
                lines.append("")
            opts = [a for a in sp._actions if a.dest != "help"]
            if not opts:
                lines.append("(no options)")
            for a in opts:
                help_text = f": {a.help}" if a.help else ""
                if a.option_strings:
                    default = "" if a.default is None else f" (default `{a.default}`)"
                    typ = f", type `{a.type.__name__}`" if a.type else ""
                    lines.append(
                        f"- `{'`, `'.join(a.option_strings)}` {a.metavar or '<' + a.dest + '>'}{typ}{default}{help_text}"
                    )
                else:
                    lines.append(f"- positional `{a.dest}`{help_text}")
            lines.append("")
    return "\n".join(lines)


def build_reference_schema() -> str:
    from scubadive.store import SCHEMA_V2, TaskRecord

    lines = [
        "# Reference: task store schema",
        "",
        "SQLite schema (`scubadive.store.SCHEMA_V2`) and task record fields.",
        "",
        "## `TaskRecord`",
        "",
        "| Field | Default |",
        "| --- | --- |",
    ]
    for f in dataclasses.fields(TaskRecord):
        default = "(required)" if f.default is dataclasses.MISSING else repr(f.default)
        lines.append(f"| `{f.name}` | `{default}` |")
    lines += [
        "",
        "## SQL",
        "",
        "```sql",
        SCHEMA_V2.strip(),
        "```",
        "",
        "## Notes on operations",
        "",
        "- `create_task` assigns the next id from `state.next_task_id` and bumps `state.revision`.",
        "- `activate_task` queues any other active task, marks the target active and unhidden.",
        "- `dismiss_task` sets state `done`, `hidden=True`; `finish_task` sets `done` without hiding.",
        "- All public methods hold a re-entrant lock, so a store can be shared across threads.",
        "- History ids follow `<session>/window0/itemNNNNNN`, starting at `item000001`.",
        "- Note paths used by the app convention: `memory.md`, `preferences.md` at task id 0",
        "  (permanent memory), `task1/notes.md` style for task notes.",
        "",
    ]
    return "\n".join(lines)


def build_reference_tests() -> str:
    test_dir = PKG / "tests"
    lines = [
        "# Reference: tests",
        "",
        "Generated inventory of test modules and test functions under",
        "`scubadive/tests/`. Run them with `python3 -m pytest scubadive/tests -q`.",
        "",
    ]
    total = 0
    for path in sorted(test_dir.glob("test_*.py")):
        tree = parse(path)
        names = [
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
        ]
        total += len(names)
        lines.append(f"## `{rel(path)}` ({len(names)} functions)")
        lines.append("")
        for n in names:
            lines.append(f"- `{n}`")
        lines.append("")
    lines.insert(4, f"Test functions: **{total}**. Parameterized cases and skips depend on the run.")
    lines.insert(5, "")
    return "\n".join(lines)


BUILDERS = {
    "reference-cli.md": build_reference_cli,
    "reference-config.md": build_reference_config,
    "reference-events.md": build_reference_events,
    "reference-errors.md": build_reference_errors,
    "reference-symbols.md": build_reference_symbols,
    "reference-schema.md": build_reference_schema,
    "reference-tests.md": build_reference_tests,
}


def build_index(pages: list[tuple[str, str]]) -> str:
    lines = [
        "# LLM wiki: index",
        "",
        "Machine-friendly documentation for the clean-room Scubadive rebuild. Start",
        "with `overview.md`, then follow the links below. Generated reference",
        "pages are rebuilt from source by `python3 tools/build_wiki.py`.",
        "",
        "Pages:",
        "",
    ]
    for name, desc in pages:
        lines.append(f"- [`{name}`]({name}): {desc}")
    lines += [
        "",
        "Machine-readable metadata: [`manifest.json`](manifest.json)",
        "",
        "Repository root docs: [`../README.md`](../README.md),",
        "[`../docs/PROTOCOL.md`](../docs/PROTOCOL.md),",
        "[`../FINDINGS.md`](../FINDINGS.md).",
        "",
        "## How to keep this wiki current",
        "",
        "```sh",
        "python3 tools/build_wiki.py          # regenerate",
        "python3 tools/build_wiki.py --check  # CI check",
        "```",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    sys.path.insert(0, str(ROOT))
    WIKI.mkdir(exist_ok=True)
    outputs: dict[str, str] = {}
    for fname, fn in BUILDERS.items():
        outputs[fname] = fn()

    pages = CURATED + GENERATED
    outputs["index.md"] = build_index(pages)

    manifest = {
        "wiki": "scubadive LLM wiki",
        "generated_by": "tools/build_wiki.py",
        "pages": [],
    }
    for name, desc in [("index.md", "Entry point and page list.")] + pages:
        src = ROOT / "llm-wiki" / name
        text = outputs.get(name)
        if text is None:
            if not src.exists():
                print(f"missing curated page: {name}", file=sys.stderr)
                return 2
            text = src.read_text(encoding="utf-8")
        manifest["pages"].append(
            {
                "path": name,
                "description": desc,
                "curated": name in dict(CURATED),
                "bytes": len(text.encode("utf-8")),
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            }
        )
    outputs["manifest.json"] = json.dumps(manifest, indent=2, sort_keys=True) + "\n"

    changed = []
    for name, text in outputs.items():
        target = WIKI / name
        existing = target.read_text(encoding="utf-8") if target.exists() else None
        if existing != text:
            changed.append(name)
            if not args.check:
                target.write_text(text, encoding="utf-8")
    if args.check:
        if changed:
            print(
                "wiki out of date; rebuild with tools/build_wiki.py:",
                ", ".join(changed),
                file=sys.stderr,
            )
            return 1
        print(f"wiki up to date ({len(outputs)} generated files)")
        return 0
    print(f"wrote {len(changed)} updated file(s) into {rel(WIKI)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
