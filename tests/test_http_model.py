"""零依赖 HTTP 路径的实测：起本地假服务器，验证请求构造与响应解析。

价值：证明"不装 openai SDK 也能调通"，key 到位后剩下的只是模型回答质量，
管道本身（URL / 鉴权头 / payload / 响应解析 / 图片编码）已经验证过。
"""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from code2board.agent.models import ImageInput, ModelUnavailable, OpenAICompatModel


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        self.server.captured = {
            "path": self.path,
            "auth": self.headers.get("Authorization"),
            "content_type": self.headers.get("Content-Type"),
            "body": json.loads(raw),
        }
        status = getattr(self.server, "status", 200)
        if status != 200:
            payload = json.dumps({"error": {"message": "boom"}}).encode()
        else:
            payload = json.dumps(
                {"model": "fake-1", "choices": [{"message": {"content": '{"ok": true}'}}]}
            ).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


@pytest.fixture(autouse=True)
def without_sdk(monkeypatch):
    monkeypatch.setitem(sys.modules, "openai", None)


@pytest.fixture
def server():
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    srv.status = 200
    srv.captured = {}
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv
    srv.shutdown()
    t.join(timeout=2)
    srv.server_close()


def _model(server, **kw):
    port = server.server_address[1]
    return OpenAICompatModel("deepseek", "fake-1", f"http://127.0.0.1:{port}/v1", "sk-test", **kw)


def test_text_call_uses_urllib_and_parses_reply(server):
    m = _model(server)
    assert m.client is None, "没装 SDK 时应走零依赖路径"

    reply = m.complete("你是一个助手", "分析这个固件")
    assert reply.text == '{"ok": true}'
    assert reply.model == "fake-1"

    cap = server.captured
    assert cap["path"] == "/v1/chat/completions"
    assert cap["auth"] == "Bearer sk-test"
    assert cap["content_type"] == "application/json"
    assert cap["body"]["model"] == "fake-1"
    msgs = cap["body"]["messages"]
    assert msgs[0] == {"role": "system", "content": "你是一个助手"}
    assert msgs[1] == {"role": "user", "content": "分析这个固件"}


def test_image_call_encodes_data_uri(server):
    m = _model(server)
    img = ImageInput(media_type="image/png", data=b"\x89PNG-fake")
    m.complete("sys", "看图", images=[img])

    content = server.captured["body"]["messages"][1]["content"]
    assert isinstance(content, list)
    assert content[0]["type"] == "image_url"
    assert content[0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert content[-1] == {"type": "text", "text": "看图"}


def test_http_error_becomes_model_unavailable(server):
    server.status = 401
    m = _model(server)
    with pytest.raises(ModelUnavailable) as exc:
        m.complete("s", "u")
    assert "401" in str(exc.value)


def test_connection_refused_is_model_unavailable():
    m = OpenAICompatModel("x", "m", "http://127.0.0.1:9/v1", "k", timeout=2)
    with pytest.raises(ModelUnavailable):
        m.complete("s", "u")
