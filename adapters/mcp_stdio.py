"""Minimal MCP stdio tools transport. Configure ACX_TOKEN in host environment."""

import json
import os
import sys
import urllib.error
import urllib.request

TOOLS = {
    "acx_retrieve": ("search", "query", "查询授权工作空间中的资料"),
    "acx_enhance": ("run", "question", "执行认知增强并返回任务轨迹"),
    "acx_remember": ("remember", "text", "向授权工作空间追加记忆"),
    "acx_verify": ("verify", "answer", "核验宿主模型生成的事实声明"),
}


def dispatch(method, params):
    if method == "initialize":
        supported = ("2025-06-18", "2024-11-05", "2025-03-26")
        v = params.get("protocolVersion")
        return {
            "protocolVersion": v if v in supported else supported[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "acx", "version": "0.2.1"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {
            "tools": [
                {
                    "name": k,
                    "description": d,
                    "inputSchema": {
                        "type": "object",
                        "properties": {f: {"type": "string"}},
                        "required": [f],
                    },
                }
                for k, (_, f, d) in TOOLS.items()
            ]
        }
    if method == "tools/call":
        op, field, _ = TOOLS[params["name"]]
        body = {field: params["arguments"][field]}
        url = os.environ.get("ACX_URL", "http://127.0.0.1:8765").rstrip("/")
        req = urllib.request.Request(
            url + "/api/agent/" + op,
            json.dumps(body).encode(),
            {
                "Authorization": "Bearer " + os.environ.get("ACX_TOKEN", ""),
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=150) as resp:
                result = json.load(resp)["result"]
            return {
                "content": [
                    {"type": "text", "text": json.dumps(result, ensure_ascii=False)}
                ]
            }
        except (OSError, ValueError):
            return {
                "isError": True,
                "content": [
                    {
                        "type": "text",
                        "text": "调用失败，请核对 Runtime 地址、令牌和权限",
                    }
                ],
            }
    raise KeyError(method)


def main():
    for line in sys.stdin:
        req = {}
        try:
            req = json.loads(line)
            if "id" not in req:
                continue
            result = dispatch(req["method"], req.get("params", {}))
            response = {"result": result}
        except (ValueError, KeyError, TypeError) as exc:
            response = {"error": {"code": -32602, "message": str(exc)[:150]}}
        print(
            json.dumps(
                {"jsonrpc": "2.0", "id": req.get("id"), **response}, ensure_ascii=False
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
