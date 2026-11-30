"""Application commands called by authenticated HTTP and MCP clients."""

import json
import secrets

from . import (
    config,
    host,
    knowledge,
    lab,
    memory,
    parsing,
    runtime,
    verification,
)
from .store import token_hash

KINDS = (
    "bases",
    "docs",
    "memory",
    "skills",
    "models",
    "traces",
    "checks",
    "batches",
    "diagnoses",
    "audits",
    "sets",
    "evaluations",
    "adapters",
    "logs",
    "settings",
    "queries",
)
PLATFORMS = (
    "WorkBuddy",
    "Claude",
    "Codex",
    "Cursor",
    "Dify",
    "Coze",
    "OpenClaw",
    "LangGraph",
    "通用 Agent",
)
SCOPES = {
    "search": "retrieve",
    "run": "enhance",
    "remember": "memory:write",
    "verify": "verify",
}


def required(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("请填写必填内容")
    return value.strip()


def state(store, preview=False):
    data = {
        k: store.all(k)
        for k in KINDS
        if k not in {"docs", "models", "skills"}
    }
    inventory = host.discover(preview=preview)
    data["models"] = []
    data["skills"] = inventory["skills"]
    data["plugins"] = inventory["plugins"]
    data["host"] = inventory
    data["docs"] = [
        {
            **{k: v for k, v in d.items() if k not in {"chunks", "sections"}},
            "count": len(d["chunks"]),
        }
        for d in store.all("docs")
    ]
    data["settings"] = {
        k: {**base, **store.config(k)} for k, base in config.DEFAULTS.items()
    }
    data["settings"]["rag"]["embedding"] = "本地哈希向量"
    data["settings"]["rag"]["embeddingModel"] = ""
    data["workspace"] = store.workspace
    return data


def command(store, op, data, *, preview=False):
    key = data.get("id")
    if op == "host-scan":
        return host.discover(preview=preview)
    if op == "settings":
        return config.save(store, data["group"], data["values"])
    if op == "base":
        if key:
            store.get("bases", key)
        return store.put(
            "bases", {"name": required(data, "name"), "note": data.get("note", "")}, key
        )
    if op == "delete":
        kind = data["kind"]
        if kind not in {
            "bases",
            "docs",
            "memory",
            "sets",
            "adapters",
        }:
            raise ValueError("该类型不支持删除")
        if kind == "bases":
            for d in store.all("docs"):
                if d["kb"] == key:
                    store.remove("docs", d["id"])
        if kind == "adapters":
            store.db.execute(
                "DELETE FROM access WHERE workspace=? AND adapter=?",
                (store.workspace, key),
            )
        store.remove(kind, key)
        return {"deleted": key}
    if op == "document":
        name = required(data, "name")
        sections = (
            parsing.extract(name, data["file"])
            if data.get("file")
            else [(data.get("source") or "正文", required(data, "text"))]
        )
        item = knowledge.index(store, data["kb"], name, sections, key)
        return {"id": item["id"], "count": len(item["chunks"])}
    if op == "reindex":
        docs = [x for x in store.all("docs") if x["kb"] == data["kb"]]
        store.get("bases", data["kb"])
        for d in docs:
            knowledge.index(store, d["kb"], d["name"], d["sections"], d["id"])
        return {"count": len(docs)}
    if op == "search":
        query = required(data, "query")
        hits = knowledge.search(
            store,
            query,
            data.get("kb", ""),
            data.get("mode", store.config("rag").get("mode", "混合检索")),
        )
        store.put(
            "queries", {"name": query, "kb": data.get("kb", ""), "hits": len(hits)}
        )
        return hits
    if op == "remember":
        if key:
            store.get("memory", key)
        return memory.save(store, data, key)
    if op == "merge":
        return memory.consolidate(store, data["ids"])
    if op == "dedupe":
        return memory.dedupe(store)
    if op == "import-memory":
        records = data["items"]
        if not isinstance(records, list) or len(records) > 1000:
            raise ValueError("一次最多导入 1000 条记忆")
        for row in records:
            memory.save(store, row)
        return {"count": len(records)}
    if op == "verify":
        if not store.config("verify").get("enabled", True):
            raise ValueError("请先启用幻觉检测")
        return store.put(
            "checks",
            verification.verify(store, required(data, "answer"), data.get("kb", "")),
        )
    if op == "confirm":
        item = store.get("checks", key)
        return store.put("checks", {**item, "status": "人工已复核"}, key)
    if op == "lab":
        return store.put(
            "batches", {**lab.run(store, data["cases"]), "name": required(data, "name")}
        )
    if op == "audit":
        from .audit import assess

        return assess(store, data)
    if op == "diagnose":
        return store.put(
            "diagnoses",
            lab.inspect_refusal(required(data, "request"), required(data, "answer")),
        )
    if op in {"model", "probe"}:
        raise ValueError("模型由 Agent 宿主管理，ACX 不单独配置模型 API")
    if op == "run":
        return runtime.run(store, required(data, "question"))
    if op == "set":
        cases = data["cases"]
        if not isinstance(cases, list) or not 1 <= len(cases) <= 12:
            raise ValueError("每个测试集支持 1 至 12 条问答")
        for row in cases:
            required(row, "question")
            required(row, "expected")
        return store.put("sets", {"name": required(data, "name"), "cases": cases})
    if op == "label-evaluation":
        batch = store.get("evaluations", key)
        row = next(
            (r for r in batch["rows"] if r["trace"] == data.get("trace")), None
        )
        if not row or data.get("verdict") not in (
            "正确",
            "含无依据事实",
            "其他错误",
            "无法判定",
        ):
            raise ValueError("标注或样本无效")
        row.update(verdict=data["verdict"], evidence=required(data, "evidence"))
        return store.put("evaluations", batch, key)
    if op == "compress-memory":
        row = store.get("memory", key)
        sentences = list(
            dict.fromkeys(
                line.strip() for line in row["text"].splitlines() if line.strip()
            )
        )
        return store.put(
            "memory",
            {**row, "text": "\n".join(sentences), "name": " ".join(sentences)[:65]},
            key,
        )
    if op == "evaluate":
        raise ValueError(
            "评测由 Agent 宿主当前模型执行；请在评测中心生成宿主评测指令"
        )
    if op in {"skill", "toggle-skill"}:
        raise ValueError("技能安装、启用和卸载由 Agent 宿主管理；ACX 仅提供只读清单")
    if op == "adapter":
        platform = required(data, "platform")
        scopes = data.get("scopes", [])
        if (
            platform not in PLATFORMS
            or not scopes
            or any(s not in SCOPES.values() for s in scopes)
        ):
            raise ValueError("请选择平台及有效权限")
        row = store.put(
            "adapters",
            {
                "name": platform,
                "method": data.get("method", "REST API"),
                "scopes": scopes,
                "status": "等待调用",
                "calls": 0,
            },
        )
        token = secrets.token_urlsafe(36)
        store.db.execute(
            "INSERT INTO access VALUES(?,?,?,?)",
            (token_hash(token), store.workspace, row["id"], json.dumps(scopes)),
        )
        return {**row, "token": token}
    if op == "backup":
        return {
            "format": "acx-0.1",
            "bases": store.all("bases"),
            "docs": [
                {k: v for k, v in d.items() if k in ("kb", "name", "sections")}
                for d in store.all("docs")
            ],
            "memory": store.all("memory"),
            "settings": {
                k: {f: v for f, v in store.config(k).items() if f in config.DEFAULTS[k]}
                for k in config.DEFAULTS
                if k != "routing"
            },
        }
    if op == "restore":
        b = data["backup"]
        if b.get("format") != "acx-0.1":
            raise ValueError("备份格式不兼容")
        ids = {
            r["id"]: store.put(
                "bases", {"name": required(r, "name"), "note": r.get("note", "")}
            )["id"]
            for r in b["bases"]
        }
        for r in b["docs"]:
            knowledge.index(store, ids[r["kb"]], required(r, "name"), r["sections"])
        for r in b["memory"]:
            memory.save(store, r)
        for group, values in b["settings"].items():
            if group != "routing":
                config.save(store, group, values)
        return {"count": len(ids)}
    raise ValueError("未知操作")
