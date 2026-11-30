"""OpenAI-compatible inference, using operator-owned environment secrets."""

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def model_fields(data):
    url = str(data.get("url", "")).rstrip("/")
    parsed = urllib.parse.urlsplit(url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("请输入有效的供应商基础地址，例如 https://api.openai.com/v1")
    if parsed.scheme == "http" and parsed.hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise ValueError("远程模型地址需要 HTTPS")
    env = str(data.get("keyEnv", "")).strip()
    if env and not re.fullmatch(r"ACX_MODEL_KEY_[A-Z0-9_]+", env):
        raise ValueError(
            "密钥变量名必须以 ACX_MODEL_KEY_ 开头，仅允许大写字母、数字和下划线"
        )
    if not str(data.get("model", "")).strip():
        raise ValueError("请填写模型标识")
    return {
        "name": str(data.get("name") or data["model"]),
        "provider": str(data.get("provider", "兼容接口")),
        "model": data["model"],
        "url": url,
        "keyEnv": env,
        "timeout": max(1, min(120, int(data.get("timeout", 30)))),
        "retries": max(0, min(2, int(data.get("retries", 0)))),
        "context": max(512, int(data.get("context", 8192))),
        "role": data.get("role", "对话模型"),
        "price": max(0, float(data.get("price", 0))),
        "tools": bool(data.get("tools")),
        "reasoning": bool(data.get("reasoning")),
        "status": "待测试",
    }


def complete(model, messages, budget):
    env = model.get("keyEnv")
    key = os.environ.get(env, "") if env else ""
    if env and not key:
        raise ValueError("服务端尚未设置指定的模型密钥变量")
    body = {
        "model": model["model"],
        "messages": messages,
        "max_tokens": min(int(budget), model["context"] // 2),
    }
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(
        model["url"] + "/chat/completions", json.dumps(body).encode(), headers
    )
    for attempt in range(model["retries"] + 1):
        try:
            with urllib.request.build_opener(NoRedirect()).open(
                req, timeout=model["timeout"]
            ) as resp:
                data = json.loads(resp.read(4_000_000))
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("模型返回空正文")
            return content, data.get("usage", {}).get("total_tokens")
        except urllib.error.HTTPError as e:
            if attempt < model["retries"] and (e.code == 429 or e.code >= 500):
                time.sleep(0.2 * (attempt + 1))
                continue
            labels = {
                401: "认证失败",
                402: "账户余额不足",
                403: "权限不足",
                404: "模型或地址不存在",
                429: "请求限流",
            }
            raise ValueError(
                f"模型服务 {e.code} · {labels.get(e.code, '服务异常')}"
            ) from None
        except (OSError, KeyError, IndexError, TypeError, json.JSONDecodeError):
            if attempt == model["retries"]:
                raise ValueError(
                    "无法获得有效模型响应，请检查连接、超时和接口格式"
                ) from None
