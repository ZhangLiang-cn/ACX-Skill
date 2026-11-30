import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from acx import models
from acx.server import handler
from acx.store import Database

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def serving(factory):
    server = ThreadingHTTPServer(("127.0.0.1", 0), factory)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


class FixtureModel(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if payload["model"] == "fail":
            self.send_error(402)
            return
        answer = (
            "手册要求10日内审批。"
            if "参考资料" in payload["messages"][1]["content"]
            else "缺少来源"
        )
        data = json.dumps(
            {
                "choices": [{"message": {"content": answer}}],
                "usage": {"total_tokens": 35},
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class FixtureEmbedding(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        texts = payload["input"]
        rows = (
            [
                {"index": 1, "embedding": [2.0, 0.0]},
                {"index": 0, "embedding": [1.0, 0.0]},
            ]
            if len(texts) == 2
            else [{"index": 0, "embedding": [1.0, 0.0]}]
        )
        data = json.dumps({"data": rows, "usage": {"prompt_tokens": len(texts)}}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class HTTP(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.database = Database(tmp.name)
        self.port = self.enterContext(serving(handler(self.database)))
        self.headers = {"Content-Type": "application/json", "X-ACX-Console": "1"}

    def req(self, path, data=None, headers=None, port=None):
        conn = http.client.HTTPConnection("127.0.0.1", port or self.port, timeout=8)
        try:
            conn.request(
                "GET" if data is None else "POST",
                path,
                json.dumps(data) if data is not None else None,
                headers=self.headers if headers is None else headers,
            )
            resp = conn.getresponse()
            return resp.status, json.loads(resp.read()), dict(resp.getheaders())
        finally:
            conn.close()

    def act(self, op, d):
        status, b, _ = self.req("/api/actions/" + op, d)
        self.assertEqual(status, 200, b)
        return b["result"]

    def test_http_workspace_and_revocation(self):
        token = self.act("adapter", {"platform": "Codex", "scopes": ["retrieve"]})
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token["token"],
        }
        self.assertEqual(
            self.req("/api/agent/search", {"query": "手册"}, headers)[0], 200
        )
        self.assertEqual(
            self.req("/api/agent/remember", {"text": "sample"}, headers)[0], 403
        )
        self.assertEqual(self.req("/api/actions/base", {"name": "x"}, headers)[0], 403)
        self.assertNotIn(token["token"], str(self.req("/api/state")[1]))
        self.act("delete", {"kind": "adapters", "id": token["id"]})
        self.assertEqual(
            self.req("/api/agent/search", {"query": "手册"}, headers)[0], 401
        )

    def test_origin_enforcement_and_atomic_import(self):
        self.assertEqual(
            self.req(
                "/api/actions/base",
                {"name": "a"},
                {**self.headers, "Origin": "https://untrusted.invalid"},
            )[0],
            403,
        )
        self.assertEqual(
            self.req(
                "/api/actions/import-memory", {"items": [{"text": "ok"}, {"text": ""}]}
            )[0],
            422,
        )
        self.assertEqual(self.req("/api/state")[1]["memory"], [])

    def test_preview_cookie_separation_and_model_block(self):
        port = self.enterContext(serving(handler(self.database, True)))
        cookie = self.req("/api/state", port=port)[2]["Set-Cookie"].split(";")[0]
        owner = {**self.headers, "Cookie": cookie}
        self.assertEqual(
            self.req("/api/actions/base", {"name": "private"}, owner, port)[0], 200
        )
        self.assertEqual(
            self.req("/api/state", headers=owner, port=port)[1]["bases"][0]["name"],
            "private",
        )
        self.assertFalse(self.req("/api/state", port=port)[1]["bases"])
        self.assertEqual(
            self.req("/api/actions/probe", {"id": "anything"}, owner, port)[0], 422
        )

    def test_fixed_model_four_way_comparison(self):
        model_port = self.enterContext(serving(FixtureModel))
        model = self.act(
            "model",
            {
                "name": "协议测试夹具",
                "model": "test",
                "url": f"http://127.0.0.1:{model_port}/v1",
                "price": 2,
            },
        )
        kb = self.act("base", {"name": "手册"})
        self.act(
            "document",
            {"kb": kb["id"], "name": "手册.txt", "text": "手册要求10日内审批。"},
        )
        dataset = self.act(
            "set",
            {
                "name": "夹具集",
                "cases": [{"question": "手册审批要求", "expected": "10日"}],
            },
        )
        with patch.dict(os.environ, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}):
            r = self.act("evaluate", {"set": dataset["id"], "modelId": model["id"]})
        self.assertEqual([x["passed"] for x in r["rows"]], [False, True, True, True])
        self.assertTrue(
            all(x["tokens"] == 35 and x["model"] == "协议测试夹具" for x in r["rows"])
        )

    def test_embedding_provider_probe_and_response_order(self):
        port = self.enterContext(serving(FixtureEmbedding))
        model = self.act(
            "model",
            {
                "name": "Embedding 协议夹具",
                "provider": "其他兼容接口",
                "model": "embedding-test",
                "url": f"http://127.0.0.1:{port}/v1",
                "role": "Embedding（登记）",
            },
        )
        with patch.dict(os.environ, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}):
            vectors = models.embed(model, ["第一条", "第二条"])
            self.assertEqual(vectors, [[1.0, 0.0], [2.0, 0.0]])
            result = self.act("probe", {"id": model["id"]})
        self.assertEqual(result["status"], "连接成功")

    def test_model_error_trace_and_gateway(self):
        p = self.enterContext(serving(FixtureModel))
        model = self.act(
            "model",
            {"name": "失败夹具", "model": "fail", "url": f"http://127.0.0.1:{p}/v1"},
        )
        with patch.dict(os.environ, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}):
            self.assertIn("402", self.act("probe", {"id": model["id"]})["status"])
            self.assertEqual(
                self.act("run", {"question": "测试", "modelId": model["id"]})["status"],
                "失败",
            )
        token = self.act("adapter", {"platform": "通用 Agent", "scopes": ["enhance"]})
        status, r, _ = self.req(
            "/v1/chat/completions",
            {"messages": [{"role": "user", "content": "测试"}]},
            {
                "Content-Type": "application/json",
                "Authorization": "Bearer " + token["token"],
            },
        )
        self.assertEqual(status, 200)
        self.assertIn("content", r["choices"][0]["message"])

    def test_mcp_stdio_retrieve(self):
        kb = self.act("base", {"name": "手册"})
        self.act(
            "document", {"kb": kb["id"], "name": "手册.md", "text": "检索夹具材料。"}
        )
        token = self.act("adapter", {"platform": "Claude", "scopes": ["retrieve"]})
        req = [
            {
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-06-18"},
            },
            {"id": 2, "method": "tools/list"},
            {
                "id": 3,
                "method": "tools/call",
                "params": {"name": "acx_retrieve", "arguments": {"query": "夹具"}},
            },
        ]
        lines = "".join(json.dumps({"jsonrpc": "2.0", **r}) + "\n" for r in req)
        env = {
            **os.environ,
            "NO_PROXY": "127.0.0.1",
            "no_proxy": "127.0.0.1",
            "ACX_TOKEN": token["token"],
            "ACX_URL": f"http://127.0.0.1:{self.port}",
        }
        p = subprocess.run(
            [sys.executable, str(ROOT / "adapters/mcp_stdio.py")],
            input=lines,
            text=True,
            capture_output=True,
            env=env,
            check=True,
        )
        init, listing, call = map(json.loads, p.stdout.splitlines())
        self.assertEqual(init["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(listing["result"]["tools"]), 3)
        self.assertIn("手册.md", call["result"]["content"][0]["text"])
