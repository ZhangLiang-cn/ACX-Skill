"""Supported settings and server-side constraints."""

DEFAULTS = {
    "cognitive": {
        "enabled": True,
        "mode": "均衡增强",
        "budget": 1024,
        "complexity": True,
        "contextual": True,
        "knowledge": True,
        "reasoning": True,
        "planning": True,
        "planner": True,
        "reflection": False,
        "selfcheck": True,
        "tools": False,
        "discovery": True,
        "experience": True,
        "dynamic": True,
        "compression": True,
        "complexPolicy": "深度增强",
        "simplePolicy": "轻量增强",
        "adaptive": False,
        "fallback": False,
    },
    "rag": {
        "chunk": 600,
        "mode": "混合检索",
        "embedding": "本地哈希向量",
        "embeddingModel": "",
        "reranker": "关闭",
    },
    "memory": {"extract": False, "decay": True, "isolation": "独立工作空间"},
    "verify": {
        "enabled": True,
        "strictness": "标准",
        "coverage": 75,
        "correct": False,
        "correctMinSources": 2,
        "correctMinScore": 90,
        "second": True,
        "citations": True,
        "warn": True,
        "rounds": 1,
        "unknown": "说明证据不足",
    },
    "routing": {"primary": "", "fallback": ""},
    "general": {
        "name": "本地工作空间",
        "theme": "明亮",
        "language": "简体中文",
        "font": 15,
    },
}
CHOICES = {
    "mode": None,
    "theme": ["明亮", "深色", "跟随系统"],
    "strictness": ["宽松", "标准", "严格"],
    "unknown": ["说明证据不足", "转人工复核"],
    "embedding": ["本地哈希向量", "外部 Embedding", "外部 Embedding（待接入）"],
    "reranker": ["关闭", "词面重排序"],
    "language": ["简体中文"],
    "isolation": ["独立工作空间"],
}
MODES = ["轻量增强", "均衡增强", "深度增强", "自定义增强"]


def save(store, group, data):
    if group not in DEFAULTS:
        raise ValueError("未知设置分组")
    out = {
        **DEFAULTS[group],
        **{k: v for k, v in store.config(group).items() if k in DEFAULTS[group]},
    }
    for k, v in data.items():
        if k not in out or type(v) is not type(DEFAULTS[group][k]):
            raise ValueError("设置字段或类型无效")
        options = CHOICES.get(k)
        if k in ("mode", "complexPolicy", "simplePolicy"):
            options = ["混合检索", "BM25", "向量检索", "本地向量"] if group == "rag" else MODES
        if options and v not in options:
            raise ValueError("设置选项无效")
        bounds = {
            "coverage": (10, 100),
            "chunk": (80, 2400),
            "budget": (64, 32768),
            "rounds": (0, 4),
            "correctMinSources": (2, 5),
            "correctMinScore": (80, 100),
            "font": (13, 19),
        }
        if k in bounds and not bounds[k][0] <= v <= bounds[k][1]:
            raise ValueError("数值超出允许范围")
        if k in ("primary", "fallback") and v:
            model = store.get("models", v)
            if group == "routing" and model.get("role", "对话模型") != "对话模型":
                raise ValueError("默认路由只能选择对话模型")
        if group == "rag" and k == "embeddingModel" and v:
            model = store.get("models", v)
            if model.get("role") != "Embedding（登记）":
                raise ValueError("RAG 只能选择用途为 Embedding 的模型")
        out[k] = v
    if group == "rag" and out.get("embedding") in (
        "外部 Embedding",
        "外部 Embedding（待接入）",
    ):
        model_id = out.get("embeddingModel", "")
        if not model_id:
            raise ValueError("启用外部 Embedding 前，请先选择 Embedding 模型")
        if store.get("models", model_id).get("role") != "Embedding（登记）":
            raise ValueError("当前选择的模型不是 Embedding 模型")
    return store.put(
        "settings", {**out, "version": store.config(group).get("version", 0) + 1}, group
    )
