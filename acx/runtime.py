"""Prepare an attributable cognitive context package for the Agent host model."""

import time

from . import host, knowledge, memory, planning, reasoning


def run(store, question, model_id="", variant="完整 ACX", *, experiment=False):
    started = time.monotonic()
    cognitive = store.config("cognitive")
    enabled = cognitive.get("enabled", True)
    complexity, mode, budget = planning.strategy(question, cognitive)
    verify_policy = store.config("verify")
    plan_result = planning.build_plan(
        question,
        None,
        complexity,
        cognitive,
        enabled=enabled,
        rag_only=False,
        verify_enabled=verify_policy.get("enabled", True),
        experiment=experiment,
    )
    actions = plan_result["actions"]
    action_set = set(actions)
    hits = (
        knowledge.search(
            store,
            question,
            mode=store.config("rag").get("mode", "混合检索"),
        )
        if enabled and "search_knowledge" in action_set
        else []
    )
    memories = (
        memory.recall(store, question)
        if enabled and "recall_memory" in action_set
        else []
    )
    inventory = host.discover()
    matching_skills = [
        item["name"]
        for item in inventory["skills"]
        if item["name"].lower() in question.lower()
        or any(
            word and word.lower() in question.lower()
            for word in item.get("tags", "").replace("，", "、").split("、")
        )
    ]
    plan = (
        planning.labels(actions)
        if enabled and cognitive.get("planning", True)
        else ["直接回答用户问题"]
    )
    context = reasoning.host_context(
        question,
        hits,
        memories,
        plan,
        cognitive if enabled else {"enabled": False, "reasoning": False},
        verify_policy,
        budget,
    )
    context["matchedSkills"] = matching_skills
    context["host"] = inventory["activeHost"] or "当前 Agent 宿主"
    elapsed = round((time.monotonic() - started) * 1000)
    steps = [
        {
            "name": "任务理解",
            "detail": {
                "请求": question,
                "复杂度": complexity,
                "增强模式": mode,
                "模型调用": "由宿主 Agent 当前会话模型负责",
            },
            "elapsedMs": elapsed,
        },
        {
            "name": "知识与记忆检索",
            "detail": {
                "证据": hits,
                "记忆": memories,
                "实际检索": bool(hits),
            },
            "elapsedMs": elapsed,
        },
        {
            "name": "宿主执行上下文",
            "detail": context,
            "elapsedMs": elapsed,
        },
    ]
    return store.put(
        "traces",
        {
            "name": question[:64],
            "question": question,
            "model": "宿主当前模型",
            "modelId": "host-managed",
            "status": "待宿主生成",
            "error": None,
            "answer": "",
            "context": context,
            "steps": steps,
            "tokens": None,
            "cost": None,
            "ms": elapsed,
            "variant": "宿主模型增强",
            "policy": cognitive,
        },
    )
