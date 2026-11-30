import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path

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

    def test_host_runtime_prepares_context_without_model_registry(self):
        kb = self.act("base", {"name": "手册"})
        self.act(
            "document",
            {"kb": kb["id"], "name": "手册.txt", "text": "手册要求10日内审批。"},
        )
        state = self.req("/api/state")[1]
        self.assertEqual(state["models"], [])
        self.assertIn("host", state)
        trace = self.act("run", {"question": "手册审批要求"})
        self.assertEqual(trace["status"], "待宿主生成")
        self.assertEqual(trace["modelId"], "host-managed")
        self.assertIn("10日", str(trace["context"]["evidence"]))
        self.assertIn("Agent 宿主", trace["context"]["executionBoundary"])

    def test_separate_model_configuration_is_rejected(self):
        status, body, _ = self.req(
            "/api/actions/model",
            {"name": "不应添加", "model": "external-model", "url": "https://example.com/v1"},
        )
        self.assertEqual(status, 422)
        self.assertIn("宿主管理", body["error"])

    def test_agent_verify_scope(self):
        kb = self.act("base", {"name": "核验手册"})
        self.act(
            "document",
            {"kb": kb["id"], "name": "核验手册.md", "text": "采购申请应在10日内完成审批。"},
        )
        token = self.act("adapter", {"platform": "WorkBuddy", "scopes": ["verify"]})
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token["token"],
        }
        status, body, _ = self.req(
            "/api/agent/verify",
            {"answer": "采购申请应在10日内完成审批。"},
            headers,
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["result"]["claims"][0]["verdict"], "与原文一致")

    def test_openai_gateway_is_disabled(self):
        status, body, _ = self.req(
            "/v1/chat/completions",
            {"messages": [{"role": "user", "content": "测试"}]},
        )
        self.assertEqual(status, 410)
        self.assertIn("宿主当前已接入的模型", body["error"])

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
        self.assertEqual(len(listing["result"]["tools"]), 4)
        self.assertIn("手册.md", call["result"]["content"][0]["text"])
