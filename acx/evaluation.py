"""Paired evaluation on a fixed model and test set."""

from .runtime import run


def evaluate(store, dataset, model_id):
    if not model_id:
        raise ValueError("同模型对照需要先配置并选择真实对话模型")
    if model_id != "local-extract":
        store.get("models", model_id)
    cases = dataset["cases"]
    rows = []
    for variant in ("原始模型", "普通 RAG", "ACX 增强", "完整 ACX"):
        for case in cases:
            trace = run(store, case["question"], model_id, variant, experiment=True)
            rows.append(
                {
                    "group": variant,
                    "question": case["question"],
                    "expected": case["expected"],
                    "answer": trace["answer"],
                    "passed": trace["status"] == "完成"
                    and case["expected"] in trace["answer"],
                    "trace": trace["id"],
                    "model": trace["model"],
                    "ms": trace["ms"],
                    "tokens": trace["tokens"],
                    "cost": trace["cost"],
                    "error": trace["error"],
                }
            )
    return store.put(
        "evaluations",
        {
            "name": dataset["name"],
            "modelId": model_id,
            "rows": rows,
            "metric": "期望文本命中率",
        },
    )
