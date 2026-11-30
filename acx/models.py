"""OpenAI-compatible inference, using operator-owned environment secrets."""

import json
import math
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
    role = data.get("role", "对话模型")
    if role not in {"对话模型", "Embedding（登记）", "Reranker（登记）"}:
        raise ValueError("模型用途无效")
    return {
        "name": str(data.get("name") or data["model"]),
        "provider": str(data.get("provider", "兼容接口")),
        "model": data["model"],
        "url": url,
        "keyEnv": env,
        "timeout": max(1, min(120, int(data.get("timeout", 30)))),
        "retries": max(0, min(2, int(data.get("retries", 0)))),
        "context": max(512, int(data.get("context", 8192))),
        "role": role,
        "price": max(0, float(data.get("price", 0))),
        "tools": bool(data.get("tools")),
        "reasoning": bool(data.get("reasoning")),
        "status": "待测试",
    }


def complete(model, messages, budget):
    if model.get("role", "对话模型") != "对话模型":
        raise ValueError("当前模型用途不是对话生成模型")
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



def embed(model, texts):
    """Request vectors from an OpenAI-compatible Embedding endpoint."""
    if model.get("role") != "Embedding（登记）":
        raise ValueError("请选择用途为 Embedding 的模型")
    if (
        not isinstance(texts, list)
        or not texts
        or len(texts) > 128
        or any(not isinstance(text, str) or not text.strip() for text in texts)
    ):
        raise ValueError("Embedding 输入必须是 1 至 128 条非空文本")
    env = model.get("keyEnv")
    key = os.environ.get(env, "") if env else ""
    if env and not key:
        raise ValueError("服务端尚未设置指定的模型密钥变量")
    body = {"model": model["model"], "input": texts}
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(
        model["url"] + "/embeddings", json.dumps(body).encode(), headers
    )
    for attempt in range(model.get("retries", 0) + 1):
        try:
            with urllib.request.build_opener(NoRedirect()).open(
                req, timeout=model.get("timeout", 30)
            ) as resp:
                data = json.loads(resp.read(4_000_000))
            rows = data.get("data")
            if not isinstance(rows, list) or len(rows) != len(texts):
                raise ValueError("Embedding 返回数量与输入文本数量不一致")
            ordered = sorted(rows, key=lambda row: int(row.get("index", 0)))
            vectors = []
            dimension = None
            for row in ordered:
                embedding = row.get("embedding")
                if not isinstance(embedding, list) or not embedding:
                    raise ValueError("Embedding 返回了空向量")
                if any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(float(value))
                    for value in embedding
                ):
                    raise ValueError("Embedding 向量包含无效数值")
                if dimension is None:
                    dimension = len(embedding)
                if len(embedding) != dimension:
                    raise ValueError("Embedding 返回的向量维度不一致")
                vectors.append([float(value) for value in embedding])
            return vectors
        except urllib.error.HTTPError as exc:
            if attempt < model.get("retries", 0) and (
                exc.code == 429 or exc.code >= 500
            ):
                time.sleep(0.2 * (attempt + 1))
                continue
            labels = {
                401: "认证失败",
                402: "账户余额不足",
                403: "权限不足",
                404: "Embedding 模型或地址不存在",
                429: "请求限流",
            }
            raise ValueError(
                f"Embedding 服务 {exc.code} · {labels.get(exc.code, '服务异常')}"
            ) from None
        except ValueError:
            raise
        except (
            OSError,
            KeyError,
            IndexError,
            TypeError,
            AttributeError,
            json.JSONDecodeError,
        ):
            if attempt == model.get("retries", 0):
                raise ValueError(
                    "无法获得有效 Embedding 响应，请检查连接、超时和接口格式"
                ) from None
