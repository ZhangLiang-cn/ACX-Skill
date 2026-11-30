"""Task execution and paired evaluation. Persist evidence, settings snapshot and measured usage."""

import time

from . import knowledge, memory, models, planning, reasoning, verification


def _add_tokens(current, added):
    if current is None:
        return added
    if added is None:
        return current
    return current + added


def run(store, question, model_id="", variant="完整 ACX", *, experiment=False):
    start = time.monotonic()
    cfg = store.config("cognitive")
    enabled = cfg.get("enabled", True) and variant != "原始模型"
    complexity, mode, budget = planning.strategy(question, cfg)
    rag_only = variant == "普通 RAG"
    verify_enabled = variant == "完整 ACX"
    model_id = model_id or store.config("routing").get("primary", "")
    model = (
        store.get("models", model_id)
        if model_id and model_id != "local-extract"
        else None
    )
    plan_result = planning.build_plan(
        question,
        model,
        complexity,
        cfg,
        enabled=enabled,
        rag_only=rag_only,
        verify_enabled=verify_enabled,
        experiment=experiment,
    )
    actions = plan_result["actions"]
    action_set = set(actions)
    plan = (
        planning.labels(actions)
        if enabled and cfg.get("planning", True) and not rag_only
        else []
    )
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
    hits = (
        knowledge.search(
            store, question, mode=store.config("rag").get("mode", "混合检索")
        )
        if "search_knowledge" in action_set
        else []
    )
    memories = (
        memory.recall(store, question)
        if "recall_memory" in action_set
        else []
    )
    step(
        "知识与记忆检索",
        {
            "证据": hits,
            "记忆": [item["id"] for item in memories],
            "实际执行动作": [
                action
                for action, rows in (
                    ("search_knowledge", hits),
                    ("recall_memory", memories),
                )
                if rows
            ],
        },
    )
    skill_hits = [
        item["name"]
        for item in store.all("skills")
        if item.get("enabled")
        and any(tag in question for tag in item.get("tags", "").split("、") if tag)
    ]
    step(
        "任务规划",
        {
            "步骤": plan,
            "动作": actions,
            "规划器": plan_result["source"],
            "规划说明": plan_result["rationale"],
            "规划Token": plan_result["tokens"],
            "规划异常": plan_result["error"],
            "匹配技能": skill_hits
            if enabled and cfg.get("discovery", True) and not rag_only
            else [],
            "选择内置工具": [
                label
                for action, label in (
                    ("search_knowledge", "知识检索"),
                    ("recall_memory", "记忆召回"),
                )
                if action in action_set
            ]
            if cfg.get("tools", False)
            else [],
            "外部工具调用": 0,
        },
    )

    total_tokens = plan_result["tokens"]
    cost_parts = []
    if (
        plan_result["source"] == "模型辅助规划"
        and total_tokens is not None
        and model is not None
        and "price" in model
    ):
        cost_parts.append(total_tokens * model["price"] / 1e6)
    model_id = model_id or ""
    source = model["name"] if model else "本地证据摘录"
    if model_id == "local-extract":
        source = "演示适配器 · 本地证据摘录"
    answer = ""
    err = None
    try:
        if model:
            messages = reasoning.messages_for(
                question, model, budget, hits, memories, plan, cfg, enabled, rag_only
            )
            try:
                answer, generated_tokens = models.complete(model, messages, budget)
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
                answer, generated_tokens = models.complete(model, messages, budget)
                source = model["name"]
            total_tokens = _add_tokens(total_tokens, generated_tokens)
            if generated_tokens is not None and "price" in model:
                cost_parts.append(generated_tokens * model["price"] / 1e6)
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
                total_tokens = _add_tokens(total_tokens, extra)
                if extra is not None and "price" in model:
                    cost_parts.append(extra * model["price"] / 1e6)
        else:
            answer = (
                "\n".join(item["text"] for item in hits[:2])
                or "当前知识库没有可引用的匹配证据。"
            )
        cost = sum(cost_parts) if cost_parts else None
        step(
            "生成回答",
            {"执行器": source, "回答": answer, "Token": total_tokens, "费用": cost},
        )
        verify_options = store.config("verify")
        review = (
            verification.verify(store, answer)
            if enabled
            and verify_enabled
            and cfg.get("selfcheck", True)
            and verify_options.get("enabled", True)
            and "verify_answer" in action_set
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
        cost = sum(cost_parts) if cost_parts else None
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
