"""Task execution and paired evaluation. Persist evidence, settings snapshot and measured usage."""

import time

from . import knowledge, memory, models, planning, reasoning, verification


def run(store, question, model_id="", variant="完整 ACX", *, experiment=False):
    start = time.monotonic()
    cfg = store.config("cognitive")
    enabled = cfg.get("enabled", True) and variant != "原始模型"
    complexity, mode, budget = planning.strategy(question, cfg)
    steps = []

    def step(name, detail):
        steps.append(
            {
                "name": name,
                "detail": detail,
                "elapsedMs": round((time.monotonic() - start) * 1000),
            }
        )

    step(
        "任务理解",
        {"请求": question, "复杂度": complexity, "策略": mode, "实验组": variant},
    )
    rag_only = variant == "普通 RAG"
    hits = (
        knowledge.search(
            store, question, mode=store.config("rag").get("mode", "混合检索")
        )
        if enabled and (rag_only or cfg.get("knowledge", True))
        else []
    )
    memories = (
        memory.recall(store, question)
        if enabled and not rag_only and cfg.get("experience", True)
        else []
    )
    step("知识与记忆检索", {"证据": hits, "记忆": [m["id"] for m in memories]})
    skill_hits = [
        s["name"]
        for s in store.all("skills")
        if s.get("enabled")
        and any(t in question for t in s.get("tags", "").split("、") if t)
    ]
    plan = (
        ["检索证据", "形成回答", "逐项核验"]
        if enabled and cfg.get("planning", True) and not rag_only
        else []
    )
    step(
        "任务规划",
        {
            "步骤": plan,
            "匹配技能": skill_hits
            if enabled and cfg.get("discovery", True) and not rag_only
            else [],
            "选择内置工具": (["知识检索"] if hits else [])
            if cfg.get("tools", False)
            else [],
            "外部工具调用": 0,
        },
    )
    total_tokens, cost, err = None, None, None
    model_id = model_id or store.config("routing").get("primary", "")
    model = (
        store.get("models", model_id)
        if model_id and model_id != "local-extract"
        else None
    )
    source = model["name"] if model else "本地证据摘录"
    if model_id == "local-extract":
        source = "演示适配器 · 本地证据摘录"
    answer = ""
    try:
        if model:
            messages = reasoning.messages_for(
                question, model, budget, hits, memories, plan, cfg, enabled, rag_only
            )
            try:
                answer, total_tokens = models.complete(model, messages, budget)
            except ValueError:
                fallback = store.config("routing").get("fallback")
                if (
                    experiment
                    or variant != "完整 ACX"
                    or not fallback
                    or fallback == model_id
                    or not cfg.get("fallback", False)
                ):
                    raise
                model = store.get("models", fallback)
                answer, total_tokens = models.complete(model, messages, budget)
                source = model["name"]
            if enabled and not rag_only and cfg.get("reflection", False):
                refined, extra = models.complete(
                    model,
                    [
                        *messages,
                        {"role": "assistant", "content": answer},
                        {
                            "role": "user",
                            "content": "重新检查与参考资料的冲突，给出修订后的最终回答。",
                        },
                    ],
                    budget,
                )
                step("二次回答", {"原始回答": answer, "修订回答": refined})
                answer = refined
                total_tokens = (
                    total_tokens + extra
                    if total_tokens is not None and extra is not None
                    else None
                )
            cost = (
                total_tokens * model["price"] / 1e6
                if total_tokens is not None and model["price"]
                else None
            )
        else:
            answer = (
                "\n".join(x["text"] for x in hits[:2])
                or "当前知识库没有可引用的匹配证据。"
            )
        step("生成回答", {"执行器": source, "回答": answer, "Token": total_tokens})
        verify_options = store.config("verify")
        review = (
            verification.verify(store, answer)
            if enabled
            and cfg.get("selfcheck", True)
            and variant == "完整 ACX"
            and verify_options.get("enabled", True)
            else None
        )
        if review:
            step("结果验证", review)
            if verify_options.get("correct", False):
                if review.get("safeToAutoCorrect", False):
                    answer = review["corrected"]
                    step(
                        "自动修正",
                        {
                            "状态": "已执行",
                            "原因": review["autoCorrectionReason"],
                            "修正后回答": answer,
                        },
                    )
                else:
                    step(
                        "自动修正",
                        {
                            "状态": "已阻止",
                            "原因": review["autoCorrectionReason"],
                            "原始回答已保留": True,
                        },
                    )
        if (
            not experiment
            and hits
            and enabled
            and variant == "完整 ACX"
            and store.config("memory").get("extract", False)
        ):
            verified = next(
                (
                    row
                    for row in (review or {}).get("claims", [])
                    if row["verdict"] == "与原文一致"
                ),
                None,
            )
            if verified and not any(
                item["text"] == verified["claim"] for item in store.all("memory")
            ):
                memory.save(
                    store,
                    {
                        "text": verified["claim"],
                        "source": verified["evidence"]["name"],
                        "layer": "EM",
                    },
                )
                step("记忆沉淀", "已保存原文匹配的声明")
    except ValueError as exc:
        err = str(exc)
        step("执行失败", err)
    return store.put(
        "traces",
        {
            "name": question[:64],
            "question": question,
            "model": source,
            "modelId": model_id,
            "status": "失败" if err else "完成",
            "error": err,
            "answer": answer,
            "steps": steps,
            "tokens": total_tokens,
            "cost": cost,
            "ms": round((time.monotonic() - start) * 1000),
            "variant": variant,
            "policy": cfg,
        },
    )
