"""Minimal HTTP engine endpoint for the clean-room Scubadive rebuild.

Endpoints:
  GET  /health                    -> {"ok": true, "platform": ...}
  GET  /v1/models                 -> {"models": [...], "default": ...}
  POST /v1/session                -> create session {"id": ...}
  POST /v1/session/<id>/input     -> submit user text, returns command results
  GET  /v1/session/<id>/events    -> drain events
  DELETE /v1/session/<id>         -> close session

The server is intentionally stdlib-only so it runs anywhere.
"""

from __future__ import annotations

import json
import threading
import uuid
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional
from urllib.parse import urlparse

from .config import Config
from .models import ModelError
from .session import Session, SessionError


class _App:
    def __init__(self, config: Config, observation_source=None):
        self.config = config
        self.platform_name = "memory"
        self.observation_source = observation_source
        self.sessions: dict[str, Session] = {}
        self.lock = threading.Lock()
        self.closed = False

    def new_session(self) -> str:
        # Each echo provider consumes its own queue of replies.
        spec = self.config.model(self.config.default_model)
        if isinstance(spec.extra.get("replies"), list):
            spec = replace(spec, extra={**spec.extra, "replies": list(spec.extra["replies"])})
        source = self.observation_source() if self.observation_source else None
        session = Session(spec, config=self.config, platform=source, vision=source is not None)
        sid = uuid.uuid4().hex
        with self.lock:
            if self.closed:
                session.close()
                raise SessionError("Server closed.")
            self.sessions[sid] = session
        return sid

    def get(self, sid: str) -> Session | None:
        with self.lock:
            return self.sessions.get(sid)

    def close(self) -> None:
        with self.lock:
            self.closed = True
            sessions = list(self.sessions.values())
            self.sessions.clear()
        for session in sessions:
            session.close()


class EngineServer(ThreadingHTTPServer):
    app: _App

    def server_close(self) -> None:
        super().server_close()
        if hasattr(self, "app"):
            self.app.close()


def _make_handler(app: _App):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, obj: Any) -> None:
            data = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict[str, Any]:
            n = int(self.headers.get("Content-Length", 0) or 0)
            if n == 0:
                return {}
            if n < 0 or n > 65536 or self.headers.get_content_type() != "application/json":
                raise ValueError("Invalid request body")
            body = json.loads(self.rfile.read(n))
            if not isinstance(body, dict):
                raise TypeError("Expected an object")
            return body

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/health":
                self._send(200, {"ok": True, "platform": app.platform_name})
                return
            if path == "/v1/models":
                self._send(
                    200,
                    {
                        "default": app.config.default_model,
                        "models": [
                            {
                                "id": m.id,
                                "provider": m.provider,
                                "model": m.model,
                                "label": m.label,
                                "caption": m.caption,
                            }
                            for m in app.config.models
                        ],
                    },
                )
                return
            if path.startswith("/v1/session/") and path.endswith("/events"):
                sid = path[len("/v1/session/") : -len("/events")]
                session = app.get(sid)
                if session is None:
                    self._send(404, {"error": "unknown session"})
                    return
                with session.lock:
                    events = [event.to_dict() for event in session.events]
                    session.events.clear()
                self._send(200, {"events": events})
                return
            self._send(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            try:
                body = self._body()
            except (TypeError, ValueError, RecursionError):
                self._send(400, {"error": "Expected a JSON object of at most 65536 bytes."})
                return
            if path == "/v1/session":
                if body:
                    self._send(400, {"error": "Session settings are server-side only."})
                    return
                try:
                    sid = app.new_session()
                except (KeyError, ModelError, SessionError, ValueError, OSError):
                    self._send(503, {"error": "Check the server's configured model and observation source."})
                    return
                self._send(200, {"id": sid})
                return
            if not path.startswith("/v1/session/") or not path.endswith("/input"):
                self._send(404, {"error": "not found"})
                return
            session = app.get(path[len("/v1/session/") : -len("/input")])
            if session is None:
                self._send(404, {"error": "unknown session"})
                return
            text = body.get("text")
            steps = body.get("max_steps", 1)
            if (body.keys() - {"text", "max_steps"} or not isinstance(text, str)
                    or not text.strip() or type(steps) is not int or not 1 <= steps <= 32):
                self._send(400, {"error": "Expected text and optional max_steps (1 to 32)."})
                return
            outcome: dict[str, Any]
            with session.lock:
                try:
                    results = session.send(text, max_steps=steps)
                except SessionError:
                    status = 409
                    outcome = {"ok": False, "error": "Session closed or observation unavailable."}
                except Exception:  # noqa: BLE001 - provider exceptions can contain private data
                    status = 502
                    outcome = {"ok": False, "error": "Session failed before completion."}
                else:
                    error = session.last_error
                    status = 422 if error else 200
                    outcome = {"ok": not error, "results": [r.to_wire() for r in results]}
                    if error:
                        outcome["error"] = error
                outcome["record"] = session.record
            self._send(status, outcome)

        def do_DELETE(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path.startswith("/v1/session/"):
                with app.lock:
                    session = app.sessions.pop(path[len("/v1/session/") :], None)
                if session is not None:
                    session.close()
                    self._send(200, {"ok": True})
                    return
            self._send(404, {"error": "unknown session"})

        def log_message(self, format: str, *args: Any) -> None:
            pass

    return Handler


def make_server(
    config: Config,
    host: str = "127.0.0.1",
    port: int = 8765,
    platform_name: Optional[str] = None,
    *,
    observation_source=None,
) -> EngineServer:
    if platform_name not in (None, "memory"):
        raise ValueError("The HTTP engine supports memory input only.")
    if host not in ("127.0.0.1", "localhost"):
        raise ValueError("The HTTP engine requires a loopback address.")
    app = _App(config, observation_source)
    httpd = EngineServer((host, port), _make_handler(app))
    httpd.app = app
    return httpd


def serve(
    config: Config,
    host: str = "127.0.0.1",
    port: int = 8765,
    platform_name: Optional[str] = None,
) -> int:
    httpd = make_server(config, host, port, platform_name)
    print(
        f"Scubadive engine listening on http://{host}:{port} (platform={httpd.app.platform_name})",
        flush=True,
    )
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0
