"""Command-line interface for the clean-room Scubadive rebuild."""

from __future__ import annotations

import argparse
import json
import os
import sys
from contextlib import ExitStack, closing, nullcontext
from typing import Optional
from urllib.parse import urlsplit

from .commands import CommandError, parse_commands, parse_reply
from .config import Config, ModelSpec
from .executor import CommandResult, DesktopExecutor, ExecutorError
from .models import ModelError, ModelRegistry
from .platforms import detect_platform, get_platform
from .prompts import build_system_prompt
from .records import cleanup_failure, receipt, replay
from .session import Session, SessionError
from .store import TaskStore


def _default_config(extra_path: Optional[str] = None) -> Config:
    return Config.load(extra_path)


def _terminal_text(text: str) -> str:
    # A provider reply can contain terminal control characters.
    return text if text.isprintable() else ascii(text)


def cmd_platforms(args: argparse.Namespace) -> int:
    detected = detect_platform()
    for name in ("macos", "linux", "wsl", "windows", "memory"):
        kind = "simulated input, no capture" if name == "memory" else "native adapter, not tested"
        print(f"{name:8} {'*' if name == detected else ' '} {kind}")
    print(f"detected: {_terminal_text(detected)} (selection only, not a permission check)")
    return 0


def cmd_models(args: argparse.Namespace) -> int:
    cfg = _default_config(args.config)
    if not cfg.models:
        print("(no models configured; use run --model echo for the offline demo)")
        return 0
    reg = ModelRegistry(cfg.models)
    for spec in reg.specs():
        marker = "*" if spec.id == cfg.default_model else " "
        print(
            f"{marker} {spec.id:16} provider={spec.provider:20} model={spec.model or '-'}"
        )
    return 0


def _read_reply_text(args: argparse.Namespace) -> str:
    text = sys.stdin.read() if args.text is None else args.text
    if "\n" not in text and "\\n" in text:
        text = text.replace("\\n", "\n")
    return text


def cmd_parse(args: argparse.Namespace) -> int:
    text = _read_reply_text(args)
    pic = None
    if args.width and args.height:
        from .geometry import Picture

        pic = Picture(args.width, args.height)
    if args.strict:
        try:
            cmds = parse_commands(text, pic)
        except CommandError as exc:
            print(f"error: {_terminal_text(str(exc))}", file=sys.stderr)
            return 1
        err = None
    else:
        cmds, err = parse_reply(text, pic)
    for c in cmds:
        print(json.dumps(c.__dict__, default=str))
    if err:
        print(f"error: {_terminal_text(err)}", file=sys.stderr)
        return 1
    return 0


def _target(args: argparse.Namespace, cfg: Config) -> str:
    if not (args.live or args.vision):
        if args.platform and args.platform != "memory":
            raise ValueError("Native input requires --live. Omit --platform for rehearsal.")
        return "memory"
    name = args.platform or cfg.platform or detect_platform()
    if name.lower() in ("memory", "test", "mock"):
        raise ValueError("Select a native platform for --live or --vision.")
    return name


def cmd_replay(args: argparse.Namespace) -> int:
    with open(args.file, encoding="utf-8") as stream:
        for line in replay(stream):
            print(line)
    return 0


def _record_file(path):
    return open(path, "x", encoding="utf-8") if path else nullcontext()


def _save(stream, rows) -> None:
    if stream is not None:
        for row in rows:
            print(json.dumps(row), file=stream)
        stream.flush()


def cmd_exec(args: argparse.Namespace) -> int:
    cfg = _default_config(args.config)
    if args.vision and not args.live:
        raise ValueError("For literal capture commands use exec --live --vision.")
    platform = get_platform(_target(args, cfg))
    print(f"target={platform.name} ({'live' if args.live else 'rehearsal'})", file=sys.stderr)
    ex = DesktopExecutor(platform, allow_capture=args.vision)
    text = _read_reply_text(args)
    pic = platform.picture()
    commands, error = parse_reply(text, pic, max_bytes=min(cfg.max_command_bytes, cfg.max_reply_bytes))
    with _record_file(args.record) as stream:
        if error or not commands:
            reason = "invalid_reply" if error else "empty_reply"
            prefix = [CommandResult(cmd, False) for cmd in commands]
            _save(stream, [receipt(platform.name, r, rejection=reason) for r in (prefix or [None])])
            raise ValueError(error or "No commands to execute.")

        def report(result: CommandResult) -> None:
            row = receipt(platform.name, result, dry_run=getattr(platform, "dry_run", False))
            _save(stream, [row])
            status = "ok" if result.ok else "error"
            detail = {**result.detail, "effect": row["effect"], "evidence": row["evidence"]}
            message = _terminal_text(result.error) if result.error else json.dumps(detail)
            print(f"{status}\t{_terminal_text(result.command.raw)}\t{message}")

        try:
            results = ex.execute_reply(commands, pic, on_result=report)
            return 0 if all(r.ok for r in results) else 1
        finally:
            try:
                ex.release_all()
            except BaseException:
                _save(stream, [cleanup_failure(platform.name)])
                raise


def _review(command: str) -> bool:
    print(f"Proposed action: {command!a}. Dispatch it? [y/N] ", end="", file=sys.stderr, flush=True)
    return sys.stdin.readline().strip().lower() == "y"


def _run_spec(cfg: Config, model: str | None) -> ModelSpec:
    if model == "echo" and not any(m.id == "echo" for m in cfg.models):
        return ModelSpec(id="echo", provider="echo", extra={
            "reply": "circle 80,60,12 red\nclick 80,60\nclick 80,60"
        })
    if not cfg.models:
        raise ValueError("Configure a model or use --model echo for the offline demo.")
    spec = cfg.model(model)
    if spec.id == "echo" and spec.provider.lower() != "echo":
        raise ValueError("The echo ID is reserved for the offline demo.")
    return spec


def cmd_run(args: argparse.Namespace) -> int:
    cfg = _default_config(args.config)
    spec = _run_spec(cfg, args.model)
    if (args.live or args.vision) and spec.provider.lower() == "echo":
        raise ValueError("The echo demo cannot use live input or vision.")
    if args.live and not sys.stdin.isatty():
        raise ValueError("Live model actions require an interactive terminal for review.")
    name = _target(args, cfg)
    target = name if args.live else "memory"
    print(f"target={target} model={spec.id} provider={spec.provider}", file=sys.stderr)
    if args.vision:
        recipient = spec.id
        if spec.provider.lower() in ("openai", "openai-compatible", "openai_compatible", "http"):
            recipient = urlsplit(spec.base_url or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").hostname
        print(f"Vision: full {name} display sent to {recipient} before each decision.", file=sys.stderr)

    def on_event(ev) -> None:
        if args.verbose:
            print(f"[{ev.type}] {json.dumps(ev.payload, default=str)[:300]}", file=sys.stderr)

    with ExitStack() as stack:
        store = stack.enter_context(closing(TaskStore(cfg.store_path()))) if args.persist else None
        stream = stack.enter_context(_record_file(args.record))
        session = Session(spec, config=cfg, platform_name=name, live=args.live, vision=args.vision,
                          review=_review if args.live else None, store=store, on_event=on_event)

        @stack.callback
        def close_session() -> None:
            saved = len(session.record)
            try:
                session.close()
            finally:
                _save(stream, session.record[saved:])

        if args.prompt is None:
            print("Type a request, or :quit to exit.", file=sys.stderr)
        failed = False
        for line in sys.stdin if args.prompt is None else [args.prompt]:
            if args.prompt is None and line.strip() in (":quit", ":q", "quit", "exit"):
                break
            if not line.strip():
                if args.prompt is not None:
                    raise ValueError("A request is required.")
                continue
            try:
                results = session.send(line.strip(), max_steps=args.steps)
            finally:
                _save(stream, session.record)
            for r in results:
                line = r.command.raw + (f"  {r.error}" if r.error else "")
                print(("ok    " if r.ok else "error ") + _terminal_text(line))
            if args.live:
                for row in session.record:
                    print(f"{row['effect']}: {row['evidence']}", file=sys.stderr)
            if session.last_error:
                print(f"error: {_terminal_text(session.last_error)}", file=sys.stderr)
                failed = True
            if session.stopped:
                break
        return int(failed)


def cmd_prompt(args: argparse.Namespace) -> int:
    print(build_system_prompt(picture_width=args.width, picture_height=args.height))
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .server import serve

    cfg = _default_config(args.config)
    return serve(
        cfg,
        host=args.host or cfg.host,
        port=args.port or cfg.port,
        platform_name=args.platform,
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scubadive",
        description="Rehearse desktop commands and review model actions",
    )
    p.add_argument("--config", help="config file (JSON or TOML)")
    sub = p.add_subparsers(dest="command")

    sp = sub.add_parser("platforms", help="list platform backends")
    sp.set_defaults(func=cmd_platforms)

    sp = sub.add_parser("models", help="list configured models")
    sp.set_defaults(func=cmd_models)

    sp = sub.add_parser("parse", help="parse a reply into commands")
    sp.add_argument("text", nargs="?")
    sp.add_argument("--width", type=float)
    sp.add_argument("--height", type=float)
    sp.add_argument("--strict", action="store_true")
    sp.set_defaults(func=cmd_parse)

    sp = sub.add_parser("replay", help="inspect a recording offline, without sending commands")
    sp.add_argument("file")
    sp.set_defaults(func=cmd_replay)

    sp = sub.add_parser("exec", allow_abbrev=False, help="execute a reply's commands")
    sp.add_argument("text", nargs="?")
    sp.add_argument("--platform")
    sp.add_argument("--record", metavar="FILE", help="create a sanitized JSONL action record")
    sp.add_argument("--live", action="store_true", help="send these literal commands to the desktop")
    sp.add_argument("--vision", action="store_true", help="allow explicit screenshot commands")
    sp.set_defaults(func=cmd_exec)

    sp = sub.add_parser("run", allow_abbrev=False, help="run a 1-turn or interactive session")
    sp.add_argument("prompt", nargs="?")
    sp.add_argument("--model")
    sp.add_argument("--platform")
    sp.add_argument("--steps", type=int, default=1)
    sp.add_argument("--persist", action="store_true")
    sp.add_argument("--verbose", action="store_true")
    sp.add_argument("--record", metavar="FILE", help="create a sanitized JSONL action record")
    sp.add_argument("--live", action="store_true", help="review each proposed action before desktop input")
    sp.add_argument("--vision", action="store_true", help="send a full display image to the model before every step")
    sp.set_defaults(func=cmd_run)

    sp = sub.add_parser("prompt", help="print the system prompt")
    sp.add_argument("--width", type=float)
    sp.add_argument("--height", type=float)
    sp.set_defaults(func=cmd_prompt)

    sp = sub.add_parser("serve", help="run the local HTTP engine")
    sp.add_argument("--host")
    sp.add_argument("--port", type=int)
    sp.add_argument("--platform")
    sp.set_defaults(func=cmd_serve)

    return p


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    try:
        return int(args.func(args))
    except (OSError, ValueError, KeyError, SessionError, ModelError, ExecutorError) as exc:
        print(f"error: {_terminal_text(str(exc))}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
