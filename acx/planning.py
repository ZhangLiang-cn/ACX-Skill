"""Choose task complexity, enhancement profile and generation budget."""


def strategy(question, cfg):
    complexity = (
        "复杂"
        if len(question) > 90 or any(s in question for s in ("对比", "分析", "规划"))
        else "简单"
    )
    if not cfg.get("complexity", True):
        complexity = "未分类"
    mode = cfg.get("mode", "均衡增强")
    budgets = {
        "轻量增强": 512,
        "均衡增强": 1024,
        "深度增强": 2048,
        "自定义增强": int(cfg.get("budget", 1024)),
    }
    if cfg.get("adaptive", False) and complexity != "未分类":
        mode = cfg.get(
            "complexPolicy" if complexity == "复杂" else "simplePolicy", mode
        )
    budget = (
        budgets.get(mode, 1024)
        if cfg.get("dynamic", True)
        else int(cfg.get("budget", 1024))
    )
    return complexity, mode, budget
