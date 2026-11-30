"""Threaded local Runtime. Dashboard shares APIs with restricted platform tokens."""

import argparse
import hashlib
import hmac
import http.cookies
import json
import logging
import mimetypes
import os
import secrets
import tempfile
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import lab, service
from .store import Database, Store, token_hash

ROOT = Path(__file__).resolve().parents[1]


def handler(database, preview=False):
    signing = secrets.token_bytes(32)

    class Handler(BaseHTTPRequestHandler):
        server_version = "ACX/0.2"

        def log_message(self, fmt, *args):
            pass

        def respond(self, code, body, mime="application/json", cookie=None):
            buf = (
                body
                if isinstance(body, bytes)
                else json.dumps(body, ensure_ascii=False).encode()
            )
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(buf)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            if cookie:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()
            self.wfile.write(buf)

        def space(self):
            if not preview:
                return "local", None
            cookie = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
            val = cookie["acx_workspace"].value if "acx_workspace" in cookie else ""
            key, _, sig = val.partition(".")

            def sign(s):
                return hmac.new(signing, s.encode(), hashlib.sha256).hexdigest()

            if len(key) == 32 and hmac.compare_digest(sign(key), sig):
                return key, None
            key = secrets.token_hex(16)
            return (
                key,
                f"acx_workspace={key}.{sign(key)}; Path=/; HttpOnly; SameSite=Strict",
            )

        def trusted(self):
            host = urllib.parse.urlsplit("//" + self.headers.get("Host", "")).hostname
            allowed = {"127.0.0.1", "localhost", "::1"}
            if preview:
                allowed.add("terminal.local")
            origin = self.headers.get("Origin")
            return host in allowed and (
                not origin or urllib.parse.urlsplit(origin).hostname in allowed
            )

        def do_GET(self):
            if not self.trusted():
                return self.respond(403, {"error": "工作台主机不受信任"})
            path = urllib.parse.urlsplit(self.path).path
            if path == "/api/state":
                space, cookie = self.space()
                with database.connect() as db:
                    data = service.state(Store(db, space), preview=preview)
                return self.respond(
                    200,
                    {
                        **data,
                        "preview": preview,
                        "workspace": "预览工作空间" if preview else "本地工作空间",
                    },
                    cookie=cookie,
                )
            if path == "/api/health":
                return self.respond(
                    200, {"service": "ACX", "version": "0.2.1", "runtime": "ready"}
                )
            root = (ROOT / "dist").resolve()
            file = (
                root / (urllib.parse.unquote(path).lstrip("/") or "index.html")
            ).resolve()
            if not file.is_relative_to(root) or not file.is_file():
                return self.respond(404, {"error": "找不到资源。首次启动请先构建前端"})
            return self.respond(
                200,
                file.read_bytes(),
                mimetypes.guess_type(file.name)[0] or "application/octet-stream",
            )

        def do_POST(self):
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if (
                    not 0 < size <= 8_000_000
                    or self.headers.get_content_type() != "application/json"
                ):
                    return self.respond(400, {"error": "需要有效 JSON 请求，最大 8 MB"})
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise TypeError("请求应为 JSON 对象")
                path = urllib.parse.urlsplit(self.path).path
                if path == "/v1/chat/completions":
                    return self.respond(
                        410,
                        {
                            "error": "ACX 不提供独立模型 Gateway。请使用 Agent 宿主当前已接入的模型，并通过 ACX Skill / MCP / REST 工具获取认知增强能力。"
                        },
                    )
                bearer = self.headers.get("Authorization", "")
                with database.connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    if bearer or path.startswith(("/api/agent/", "/v1/")):
                        row = (
                            db.execute(
                                "SELECT workspace,adapter,scopes FROM access WHERE token=?",
                                (token_hash(bearer.removeprefix("Bearer ")),),
                            ).fetchone()
                            if bearer.startswith("Bearer ")
                            else None
                        )
                        if not row:
                            return self.respond(401, {"error": "接入凭据无效"})
                        gateway = path == "/v1/chat/completions"
                        op = "run" if gateway else path.removeprefix("/api/agent/")
                        if not lab.permitted(
                            json.loads(row[2]), service.SCOPES.get(op, "forbidden")
                        ):
                            return self.respond(403, {"error": "未授予该操作权限"})
                        store = Store(db, row[0])
                        if gateway:
                            if data.get("stream"):
                                raise ValueError("此版本 Gateway 支持非流式请求")
                            question = "\n".join(
                                m["content"]
                                for m in data["messages"]
                                if m.get("role") == "user"
                            )
                            data = {"question": question}
                        if op == "remember" and data.get("id"):
                            raise ValueError("平台记忆权限仅支持追加")
                        result = service.command(store, op, data, preview=preview)
                        adapter = store.get("adapters", row[1])
                        store.put(
                            "adapters",
                            {
                                **adapter,
                                "calls": adapter["calls"] + 1,
                                "status": "已调用",
                            },
                            row[1],
                        )
                        store.log(adapter["name"] + " · " + op)
                        if gateway:
                            if result["error"]:
                                db.commit()
                                return self.respond(502, {"error": result["error"]})
                            result = {
                                "id": result["id"],
                                "object": "chat.completion",
                                "model": result["model"],
                                "choices": [
                                    {
                                        "index": 0,
                                        "message": {
                                            "role": "assistant",
                                            "content": result["answer"],
                                        },
                                        "finish_reason": "stop",
                                    }
                                ],
                            }
                        cookie = None
                    else:
                        if (
                            not self.trusted()
                            or self.headers.get("X-ACX-Console") != "1"
                        ):
                            return self.respond(403, {"error": "仅接受同源控制台操作"})
                        if not path.startswith("/api/actions/"):
                            return self.respond(404, {"error": "未知接口"})
                        space, cookie = self.space()
                        store = Store(db, space)
                        op = path.removeprefix("/api/actions/")
                        result = service.command(store, op, data, preview=preview)
                        if op != "backup":
                            store.log(op)
                self.respond(
                    200,
                    result if path == "/v1/chat/completions" else {"result": result},
                    cookie=cookie,
                )
            except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
                self.respond(422, {"error": str(exc)[:300]})
            except Exception:
                logging.getLogger(__name__).exception("ACX request failed")
                self.respond(500, {"error": "处理失败，请检查输入文件和 Runtime 日志"})

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    temp = tempfile.TemporaryDirectory() if args.preview else None
    db = Database(
        temp.name if temp else os.environ.get("ACX_DATA", str(Path.home() / ".acx"))
    )
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler(db, args.preview))
    print(f"ACX 0.2.1 · http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        if temp:
            temp.cleanup()


if __name__ == "__main__":
    main()
