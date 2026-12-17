"""Portable action receipts. A recording is data, never a command stream."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import TextIO

from .commands import DRAWING_NAMES, SCREENSHOT_COMMANDS, Command
from .executor import CommandResult

_INPUT = {"move", "click", "drag", "scroll", "down", "up", "press", "hold", "text", "hotkey", "release"}
_ACTIONS = _INPUT | set(DRAWING_NAMES) | set(SCREENSHOT_COMMANDS.values()) | {
    "ink", "clearAnnotations", "canvasList", "inspect", "task", "hangup", "sleep", "wait", "confirm", "reply",
}
_TARGETS = {"memory", "macos", "linux", "windows", "wsl", "custom"}
_FIELDS = {
    "target": _TARGETS,
    "reason": {"none", "invalid_reply", "empty_reply", "review_declined", "review_scope",
               "target_changed", "session_error", "execution_error", "stopped", "prior_error",
               "interrupted", "cleanup_error"},
    "action": _ACTIONS,
    "decision": {"permitted", "rejected", "skipped"},
    "effect": {"local", "dismissed", "dispatched", "failed", "skipped", "rejected"},
    "evidence": {"none", "simulated", "unverified", "observed", "mismatch"},
}


def receipt(
    target: str, result: CommandResult | None, *, rejection: str = "", dry_run: bool = False
) -> dict:
    """Build from known fields only. Raw commands, errors and details can contain private text."""
    action = result.command.name if result else "reply"
    decision = "permitted"
    evidence = "none"
    reason = rejection or "none"
    if result is None or rejection:
        decision = effect = "rejected"
    elif result.detail.get("skipped"):
        decision = effect = "skipped"
        reason = "stopped" if result.error in ("Skipped after hangup.", "Executor stopped.") else "prior_error"
    elif not result.ok:
        effect = "failed"
        reason = "interrupted" if result.detail.get("interrupted") else "execution_error"
    else:
        if result.detail.get("dismissed"):
            effect = "dismissed"
        elif (action == "release" and not result.detail.get("released")) or (
            action == "scroll" and result.command.scroll_dy == result.command.scroll_dx == 0
        ):
            effect = "local"
        elif action in _INPUT and result.detail.get("confirmation") not in ("pending", "cancelled"):
            effect = "dispatched"
        else:
            effect = "local"
        if target == "memory" or dry_run:
            evidence = "simulated"
        elif effect == "dispatched":
            evidence = "unverified"
    return {
        "v": 1,
        "target": target if target in _TARGETS else "custom",
        "action": action if action in _ACTIONS else "reply",
        "reason": reason,
        "decision": decision,
        "effect": effect,
        "evidence": evidence,
    }


def cleanup_failure(target: str) -> dict:
    row = receipt(target, CommandResult(Command("release"), False))
    row["reason"] = "cleanup_error"
    return row


def _consistent(row: dict) -> bool:
    effect, reason, evidence = row["effect"], row["reason"], row["evidence"]
    action = row["action"]
    if effect == "rejected":
        if row["decision"] != "rejected" or evidence != "none":
            return False
        if action == "reply":
            return reason in {"invalid_reply", "empty_reply", "session_error"}
        return reason in {"invalid_reply", "review_declined", "review_scope", "target_changed"}
    if action == "reply":
        return False
    if effect == "skipped":
        return row["decision"] == "skipped" and evidence == "none" and reason in {"stopped", "prior_error"}
    if row["decision"] != "permitted":
        return False
    if effect == "failed":
        return evidence == "none" and (reason in {"execution_error", "interrupted"}
                                       or (reason == "cleanup_error" and action == "release"))
    if reason != "none" or (effect == "dismissed" and action != "click"):
        return False
    if effect == "dispatched" and action not in _INPUT:
        return False
    if effect == "local" and action in _INPUT and action not in ("scroll", "release", "click"):
        return False
    if row["target"] == "memory" or evidence == "simulated":
        return evidence == "simulated"
    if effect == "dispatched":
        return evidence in {"unverified", "observed", "mismatch"}
    return evidence == "none"


def replay(stream: TextIO) -> Iterator[str]:
    """Read a bounded line at a time. Never create a platform, model or executor."""
    number = 0
    while line := stream.readline(1025):
        number += 1
        try:
            row = json.loads(line)
            if (len(line) > 1024 or not isinstance(row, dict)
                    or row.keys() != _FIELDS.keys() | {"v"}
                    or type(row["v"]) is not int or row["v"] != 1
                    or any(not isinstance(row[k], str) or row[k] not in choices for k, choices in _FIELDS.items())
                    or not _consistent(row)):
                raise ValueError
        except (ValueError, RecursionError):
            raise ValueError(f"Invalid action record at line {number}.") from None
        reason = "" if row["reason"] == "none" else "  " + row["reason"]
        yield (f"{number:>3}  {row['target']}  {row['action']}  {row['decision']}  "
               f"{row['effect']}  {row['evidence']}{reason}")
    if not number:
        raise ValueError("Empty action record.")
