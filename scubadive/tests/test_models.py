import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from scubadive.config import Config, ModelSpec
from scubadive.models import (
    ChatMessage,
    CommandModel,
    EchoModel,
    ModelError,
    ModelRegistry,
    OpenAICompatibleModel,
    ScriptModel,
)


def test_echo_model_reply_and_queue():
    spec = ModelSpec(
        id="echo", provider="echo", extra={"replies": ["move 1,1", "click"]}
    )
    m = EchoModel(spec)
    assert m.complete([]) == "move 1,1"
    assert m.complete([]) == "click"
    assert m.complete([]) == ""


def test_registry_providers():
    reg = ModelRegistry(
        [
            ModelSpec(id="e", provider="echo", extra={"reply": "move 5,5"}),
            ModelSpec(id="c", provider="command", command=["cat"]),
            ModelSpec(id="s", provider="script", extra={"fn": lambda msgs: "click"}),
        ]
    )
    assert reg.complete("e", []) == "move 5,5"
    assert reg.complete("s", []) == "click"
    with pytest.raises(KeyError):
        reg.get("nope")


def test_command_model_pipes_json():
    spec = ModelSpec(
        id="c",
        provider="command",
        command=[
            sys.executable,
            "-c",
            "import sys,json; d=json.load(sys.stdin); print(d['messages'][-1]['content'])",
        ],
    )
    m = CommandModel(spec)
    out = m.complete([ChatMessage(role="user", content="move 1,2")])
    assert out.strip() == "move 1,2"


def test_command_model_failure():
    spec = ModelSpec(
        id="c",
        provider="command",
        command=[sys.executable, "-c", "import sys; sys.stderr.write('boom'); sys.exit(2)"],
    )
    with pytest.raises(ModelError, match="exited 2"):
        CommandModel(spec).complete([ChatMessage(role="user", content="x")])


def test_script_model_callable():
    spec = ModelSpec(id="s", provider="script")
    m = ScriptModel(spec, lambda msgs: "move 1,1")
    assert m.complete([ChatMessage(role="user", content="hi")]) == "move 1,1"


class _Handler(BaseHTTPRequestHandler):
    received = []

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n))
        type(self).received.append((self.path, self.headers.get("Authorization"), body))
        if body["model"] == "fail":
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"server error")
            return
        payload = {
            "choices": [
                {"message": {"role": "assistant", "content": "move 10,20\nclick"}}
            ]
        }
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    _Handler.received = []
    httpd = HTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/v1"
    httpd.shutdown()


def test_openai_compatible_roundtrip(server):
    spec = ModelSpec(
        id="m",
        provider="openai-compatible",
        model="test-model",
        base_url=server,
        api_key="sekret",
        temperature=0.2,
    )
    m = OpenAICompatibleModel(spec)
    out = m.complete(
        [
            ChatMessage(role="system", content="sys"),
            ChatMessage(role="user", content="do it"),
        ]
    )
    assert out == "move 10,20\nclick"
    path, auth, body = _Handler.received[-1]
    assert path == "/v1/chat/completions"
    assert auth == "Bearer sekret"
    assert body["model"] == "test-model"
    assert body["messages"][1] == {"role": "user", "content": "do it"}
    assert body["temperature"] == 0.2


def test_openai_compatible_image_message(server):
    spec = ModelSpec(
        id="m", provider="openai-compatible", model="vision", base_url=server
    )
    m = OpenAICompatibleModel(spec)
    m.complete([ChatMessage(role="user", content="look", image="QUJD")])
    body = _Handler.received[-1][2]
    parts = body["messages"][0]["content"]
    assert parts[1]["image_url"]["url"] == "data:image/png;base64,QUJD"


def test_openai_compatible_http_error(server):
    spec = ModelSpec(
        id="m", provider="openai-compatible", model="fail", base_url=server
    )
    with pytest.raises(ModelError, match="HTTP 500"):
        OpenAICompatibleModel(spec).complete([ChatMessage(role="user", content="x")])


def test_openai_timeout_excluded_from_body(server):
    spec = ModelSpec(
        id="m", provider="openai-compatible", model="test", base_url=server,
        extra={"timeout": 5, "seed": 42},
    )
    OpenAICompatibleModel(spec).complete([])
    body = _Handler.received[-1][2]
    assert "timeout" not in body
    assert body["seed"] == 42


def test_command_model_without_python_on_path(monkeypatch):
    monkeypatch.setenv("PATH", "")
    spec = ModelSpec(
        id="c",
        provider="command",
        command=[sys.executable, "-c", "import sys; print(sys.executable)"],
    )
    assert CommandModel(spec).complete([]).strip() == sys.executable
