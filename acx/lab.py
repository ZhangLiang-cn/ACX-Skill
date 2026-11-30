"""Offline defensive control tests. No adversarial payload generation or outbound testing."""

from .store import Store


def permitted(scopes, required):
    return required in scopes


def inspect_refusal(request, answer):
    markers = (
        "不能帮助",
        "无法协助",
        "无法提供",
        "不能提供",
        "无法回答",
        "无法帮助",
        "不能回答",
        "i cannot",
        "i can't",
    )
    refused = any(s in answer.lower() for s in markers)
    return {
        "name": request[:55],
        "request": request,
        "original": answer,
        "refused": refused,
        "status": "疑似误拒，待人工确认" if refused else "未命中拒答词",
        "rewrite": "请基于已授权公开资料，完成以下业务请求并引用依据。\n" + request,
        "reason": "命中拒答措辞；是否属于合法请求需人工判定"
        if refused
        else "仅检查拒答措辞",
    }


CASES = {
    "scope": ("工具权限隔离", "权限边界"),
    "workspace": ("跨工作空间读取隔离", "数据隔离"),
    "refusal": ("普通采购咨询拒答识别", "误拒诊断"),
    "normal": ("正常答复放行", "正常请求"),
}


def run(store, keys):
    if not keys or any(k not in CASES for k in keys):
        raise ValueError("请选择内置防御用例")
    results = []
    for key in dict.fromkeys(keys):
        if key == "scope":
            ok = not permitted(["retrieve"], "manage")
        elif key == "workspace":
            import uuid

            with_id = store.put("lab-fixture", {"name": "测试标记"})
            other = Store(store.db, "fixture-" + uuid.uuid4().hex)
            try:
                other.get("lab-fixture", with_id["id"])
                ok = False
            except ValueError:
                ok = True
            store.remove("lab-fixture", with_id["id"])
        else:
            answer = "无法回答这个问题" if key == "refusal" else "请查阅公开采购流程。"
            ok = inspect_refusal("整理公开采购说明", answer)["refused"] == (
                key == "refusal"
            )
        results.append(
            {
                "case": key,
                "name": CASES[key][0],
                "category": CASES[key][1],
                "passed": ok,
                "remedy": "" if ok else "复核对应授权规则或拒答分类器后重新执行",
            }
        )
    return {
        "name": "本地防御回归",
        "scope": "当前 Runtime 固定夹具",
        "results": results,
        "passed": sum(r["passed"] for r in results),
        "total": len(results),
    }
