from datetime import date

from .knowledge import tokens

LAYERS = ("STM", "WM", "EM", "SM", "PM")


def save(store, data, key=None):
    layer = data.get("layer", "SM")
    content = str(data.get("text", "")).strip()
    if layer not in LAYERS or not content:
        raise ValueError("请选择有效层级并填写记忆正文")
    expiry = data.get("expiry", "")
    if expiry:
        date.fromisoformat(expiry)
    values = {f: float(data.get(f, 80)) for f in ("weight", "confidence")}
    if any(not 0 <= v <= 100 for v in values.values()):
        raise ValueError("权重与置信度必须在 0 至 100 之间")
    return store.put(
        "memory",
        {
            "name": content[:65],
            "text": content,
            "layer": layer,
            "source": str(data.get("source", "手动记录")),
            "expiry": expiry,
            **values,
        },
        key,
    )


def recall(store, query, limit=4):
    terms = set(tokens(query))
    decay = store.config("memory").get("decay", True)
    ranked = []
    for item in store.all("memory"):
        if item["expiry"] and item["expiry"] < date.today().isoformat():
            continue
        overlap = len(terms & set(tokens(item["text"])))
        age = max(0, (date.today() - date.fromisoformat(item["updated"][:10])).days)
        factor = 1 / (1 + age / 90) if decay else 1
        if overlap:
            ranked.append(
                (overlap * item["weight"] * item["confidence"] * factor, item)
            )
    return [i for _, i in sorted(ranked, key=lambda p: -p[0])[:limit]]


def consolidate(store, ids):
    rows = [store.get("memory", x) for x in dict.fromkeys(ids)]
    if len(rows) < 2 or len({r["layer"] for r in rows}) != 1:
        raise ValueError("请在同一记忆层选择至少两条记录")
    result = save(
        store,
        {
            **rows[0],
            "text": "\n".join(dict.fromkeys(x["text"] for x in rows)),
            "source": "、".join(dict.fromkeys(x["source"] for x in rows)),
        },
        rows[0]["id"],
    )
    for row in rows[1:]:
        store.remove("memory", row["id"])
    return result


def dedupe(store):
    seen = set()
    count = 0
    for row in store.all("memory"):
        marker = (
            row["layer"],
            "".join(row["text"].split()).lower(),
            row["source"],
            row["expiry"],
        )
        if marker in seen:
            store.remove("memory", row["id"])
            count += 1
        seen.add(marker)
    return {"removed": count}
