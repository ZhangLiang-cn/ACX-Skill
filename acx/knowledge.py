"""Transparent local indexing: character n-grams, BM25 and hashed-vector rank fusion."""

import hashlib
import math
import re
from collections import Counter


def tokens(text):
    parts = re.findall(r"[\u3400-\u9fff]+|[a-z0-9]+", text.lower())
    return [
        t
        for word in parts
        for t in (
            [word]
            if not re.match(r"[\u3400-\u9fff]", word)
            else list(word) + [word[i : i + 2] for i in range(len(word) - 1)]
        )
    ]


def vector(terms):
    out = Counter()
    for word in terms:
        out[
            int.from_bytes(
                hashlib.blake2b(word.encode(), digest_size=2).digest(), "big"
            )
            % 512
        ] += 1
    norm = math.sqrt(sum(x * x for x in out.values())) or 1
    return {str(k): v / norm for k, v in out.items()}


def index(store, kb, name, sections, key=None):
    store.get("bases", kb)
    clean = [(str(label), text.strip()) for label, text in sections if text.strip()]
    if not clean:
        raise ValueError("未提取到正文，扫描件需要先进行 OCR")
    digest = hashlib.sha256("\n".join(t for _, t in clean).encode()).hexdigest()
    old = next(
        (
            d
            for d in store.all("docs")
            if d["kb"] == kb and d["digest"] == digest and d["id"] != key
        ),
        None,
    )
    if old:
        raise ValueError("该知识库已有相同正文：" + old["name"])
    if key and store.get("docs", key)["kb"] != kb:
        raise ValueError("文档所属知识库不匹配")
    length = int(store.config("rag").get("chunk", 600))
    if not 80 <= length <= 2400:
        raise ValueError("分块长度应在 80 至 2400 之间")
    chunks = []
    for label, text in clean:
        for start in range(0, len(text), length - min(60, length // 5)):
            snippet = text[start : start + length]
            words = tokens(snippet)
            chunks.append(
                {
                    "source": label,
                    "text": snippet,
                    "tf": dict(Counter(words)),
                    "vector": vector(words),
                }
            )
            if start + length >= len(text):
                break
    return store.put(
        "docs",
        {
            "kb": kb,
            "name": name,
            "digest": digest,
            "sections": clean,
            "chunks": chunks,
            "bytes": sum(len(t.encode()) for _, t in clean),
        },
        key,
    )


def search(store, query, kb="", mode="混合检索", limit=5):
    settings = store.config("rag")
    if mode != "BM25" and settings.get("embedding", "").startswith("外部"):
        raise ValueError("外部 Embedding 待接入，请选择本地哈希向量或 BM25")
    words = Counter(tokens(query))
    qv = vector(words.elements())
    rows = [
        (d, i, c)
        for d in store.all("docs")
        if not kb or d["kb"] == kb
        for i, c in enumerate(d["chunks"])
    ]
    if not rows or not words:
        return []
    avg = sum(sum(c["tf"].values()) for _, _, c in rows) / len(rows)
    df = {w: sum(w in c["tf"] for _, _, c in rows) for w in words}
    scores = []
    for d, i, c in rows:
        tf = c["tf"]
        length = sum(tf.values())
        bm = sum(
            math.log1p((len(rows) - df[w] + 0.5) / (df[w] + 0.5))
            * tf[w]
            * 2.2
            / (tf[w] + 1.2 * (0.25 + 0.75 * length / max(1, avg)))
            for w in words
            if w in tf
        )
        dot = sum(val * c["vector"].get(w, 0) for w, val in qv.items())
        scores.append((bm, dot))
    ranks = [
        {
            i: rank + 1
            for rank, i in enumerate(
                sorted(range(len(rows)), key=lambda n: -scores[n][col])
            )
        }
        for col in (0, 1)
    ]
    hits = []
    for n, (d, i, c) in enumerate(rows):
        bm, dot = scores[n]
        if bm <= 0:
            continue
        score = (
            bm
            if mode == "BM25"
            else dot
            if mode == "本地向量"
            else sum(1 / (60 + r[n]) for r in ranks)
        )
        hits.append(
            {
                "document": d["id"],
                "name": d["name"],
                "source": c["source"],
                "chunk": i + 1,
                "text": c["text"],
                "score": round(score, 6),
            }
        )
    ranked = sorted(hits, key=lambda x: -x["score"])
    if settings.get("reranker") == "词面重排序":
        ranked = sorted(
            ranked[: max(limit * 3, 12)],
            key=lambda h: -len(set(words) & set(tokens(h["text"]))),
        )
    return ranked[:limit]
