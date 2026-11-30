"""Local BM25 and pluggable vector retrieval with traceable source chunks."""

import hashlib
import math
import re
from collections import Counter

from . import models


def tokens(text):
    parts = re.findall(r"[\u3400-\u9fff]+|[a-z0-9]+", text.lower())
    return [
        token
        for word in parts
        for token in (
            [word]
            if not re.match(r"[\u3400-\u9fff]", word)
            else list(word) + [word[index : index + 2] for index in range(len(word) - 1)]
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
    norm = math.sqrt(sum(value * value for value in out.values())) or 1
    return {str(key): value / norm for key, value in out.items()}


def cosine(left, right):
    if not isinstance(left, list) or not isinstance(right, list) or len(left) != len(right):
        raise ValueError("Embedding 向量维度不一致，请使用同一模型重建索引")
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def _external_embedding(settings):
    return settings.get("embedding") in (
        "外部 Embedding",
        "外部 Embedding（待接入）",
    )


def _embedding_model(store, settings):
    model_id = settings.get("embeddingModel", "")
    if not model_id:
        raise ValueError("请先在模型管理中登记 Embedding 模型，并在 RAG 设置中选择它")
    model = store.get("models", model_id)
    if model.get("role") != "Embedding（登记）":
        raise ValueError("当前 RAG 配置指向的模型不是 Embedding 模型")
    return model


def index(store, kb, name, sections, key=None):
    store.get("bases", kb)
    clean = [(str(label), text.strip()) for label, text in sections if text.strip()]
    if not clean:
        raise ValueError("未提取到正文，扫描件需要先进行 OCR")
    digest = hashlib.sha256("\n".join(text for _, text in clean).encode()).hexdigest()
    old = next(
        (
            document
            for document in store.all("docs")
            if document["kb"] == kb
            and document["digest"] == digest
            and document["id"] != key
        ),
        None,
    )
    if old:
        raise ValueError("该知识库已有相同正文：" + old["name"])
    if key and store.get("docs", key)["kb"] != kb:
        raise ValueError("文档所属知识库不匹配")
    settings = store.config("rag")
    length = int(settings.get("chunk", 600))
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

    if _external_embedding(settings):
        model = _embedding_model(store, settings)
        model_id = model["id"]
        for start in range(0, len(chunks), 32):
            batch = chunks[start : start + 32]
            vectors = models.embed(model, [chunk["text"] for chunk in batch])
            for chunk, embedding in zip(batch, vectors):
                chunk["embedding"] = embedding
                chunk["embeddingModel"] = model_id

    return store.put(
        "docs",
        {
            "kb": kb,
            "name": name,
            "digest": digest,
            "sections": clean,
            "chunks": chunks,
            "bytes": sum(len(text.encode()) for _, text in clean),
        },
        key,
    )


def search(store, query, kb="", mode="混合检索", limit=5):
    settings = store.config("rag")
    words = Counter(tokens(query))
    rows = [
        (document, index, chunk)
        for document in store.all("docs")
        if not kb or document["kb"] == kb
        for index, chunk in enumerate(document["chunks"])
    ]
    if not rows or not words:
        return []

    external = _external_embedding(settings) and mode != "BM25"
    embedding_model_id = ""
    query_embedding = None
    if external:
        model = _embedding_model(store, settings)
        embedding_model_id = model["id"]
        if any(
            chunk.get("embeddingModel") != embedding_model_id
            or not isinstance(chunk.get("embedding"), list)
            for _, _, chunk in rows
        ):
            raise ValueError(
                "文档向量索引与当前 Embedding 模型不一致，请先重建该知识库索引"
            )
        query_embedding = models.embed(model, [query])[0]

    query_vector = vector(words.elements())
    average_length = (
        sum(sum(chunk["tf"].values()) for _, _, chunk in rows) / len(rows)
    )
    document_frequency = {
        word: sum(word in chunk["tf"] for _, _, chunk in rows) for word in words
    }
    scores = []
    for document, index, chunk in rows:
        term_frequency = chunk["tf"]
        length = sum(term_frequency.values())
        bm25 = sum(
            math.log1p(
                (len(rows) - document_frequency[word] + 0.5)
                / (document_frequency[word] + 0.5)
            )
            * term_frequency[word]
            * 2.2
            / (
                term_frequency[word]
                + 1.2 * (0.25 + 0.75 * length / max(1, average_length))
            )
            for word in words
            if word in term_frequency
        )
        if external:
            vector_score = cosine(query_embedding, chunk["embedding"])
        elif mode != "BM25":
            vector_score = sum(
                value * chunk["vector"].get(word, 0)
                for word, value in query_vector.items()
            )
        else:
            vector_score = 0.0
        scores.append((bm25, vector_score))

    ranks = [
        {
            index: rank + 1
            for rank, index in enumerate(
                sorted(range(len(rows)), key=lambda item: -scores[item][column])
            )
        }
        for column in (0, 1)
    ]
    hits = []
    for index, (document, chunk_index, chunk) in enumerate(rows):
        bm25, vector_score = scores[index]
        if bm25 <= 0 and vector_score <= 0:
            continue
        score = (
            bm25
            if mode == "BM25"
            else vector_score
            if mode in ("本地向量", "向量检索")
            else sum(1 / (60 + rank[index]) for rank in ranks)
        )
        hits.append(
            {
                "document": document["id"],
                "name": document["name"],
                "source": chunk["source"],
                "chunk": chunk_index + 1,
                "text": chunk["text"],
                "score": round(score, 6),
            }
        )
    ranked = sorted(hits, key=lambda item: -item["score"])
    if settings.get("reranker") == "词面重排序":
        ranked = sorted(
            ranked[: max(limit * 3, 12)],
            key=lambda item: -len(set(words) & set(tokens(item["text"]))),
        )
    return ranked[:limit]
