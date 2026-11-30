"""Evidence alignment built on retrieved text. Lexical agreement is explicitly bounded."""

import re

from .knowledge import search, tokens


def statements(text):
    return [
        s.strip()
        for s in re.split(r"[。！？!?\n]+|(?<=\D)\.(?:\s+|$)", text)
        if s.strip()
    ]


def normalized(text):
    return re.sub(r"[\s。，,.；;：:]", "", text.lower())


def verify(store, answer, kb="", options=None):
    options = options or store.config("verify")
    threshold = min(
        1,
        max(
            0.1,
            float(options.get("coverage", 75)) / 100
            + {"宽松": -0.1, "标准": 0, "严格": 0.1}.get(options.get("strictness"), 0),
        ),
    )
    claims = statements(answer)
    if len(claims) > 64:
        raise ValueError("每次最多核验 64 条声明，请分批提交")
    rows = []
    for raw_claim in claims:
        quotes = re.findall(r"〔([^〕]+)〕", raw_claim)
        claim = re.sub(r"〔[^〕]+〕", "", raw_claim).strip()
        if not claim:
            continue
        candidates = search(store, claim, kb, limit=8)
        for n in range(options.get("rounds", 1)):
            if candidates and any(
                normalized(claim) in normalized(h["text"]) for h in candidates
            ):
                break
            supplemental = search(
                store, re.sub(r"\d+", "", claim), kb, mode="BM25", limit=8 * (n + 1)
            )
            seen = {(c["document"], c["chunk"]) for c in candidates}
            candidates.extend(
                h for h in supplemental if (h["document"], h["chunk"]) not in seen
            )
        best = None
        aligned = []
        words = set(tokens(claim))
        for hit in candidates:
            for sentence in statements(hit["text"]):
                overlap = len(words & set(tokens(sentence))) / max(1, len(words))
                if overlap >= threshold:
                    aligned.append((sentence, hit))
                rank = (normalized(claim) == normalized(sentence), overlap)
                if best is None or rank > best[0]:
                    best = (rank, sentence, hit)
        verdict, evidence, suggestion = "证据不足", None, "现有知识库不足以确认该声明。"
        if best and (best[0][1] >= threshold or best[0][0]):
            _, sentence, hit = best
            evidence = {**hit, "text": sentence}
            numbers = lambda t: re.findall(r"\d+(?:\.\d+)?", t)
            if normalized(claim) == normalized(sentence):
                verdict, suggestion = "与原文一致", sentence
            elif (
                numbers(claim)
                and numbers(sentence)
                and numbers(claim) != numbers(sentence)
            ):
                verdict, suggestion = "数字或日期冲突", sentence
            else:
                verdict, suggestion = "需独立复核", sentence
        if evidence:
            skeleton = lambda t: re.sub(r"\d+(?:\.\d+)?", "#", normalized(t))
            conflicting = [
                h
                for txt, h in aligned
                if h["document"] != evidence["document"]
                and skeleton(txt) == skeleton(evidence["text"])
                and normalized(txt) != normalized(evidence["text"])
            ]
            if conflicting:
                verdict, suggestion = (
                    "来源间冲突",
                    "所引资料相互冲突，请确认版本和适用范围。",
                )
            elif quotes and not all(
                q.replace(" ", "")
                in f"{evidence['name']}·{evidence['source']}".replace(" ", "")
                for q in quotes
            ):
                verdict = "引用位置不符"
            elif verdict == "需独立复核" and any(
                x in claim for x in ("不得", "禁止", "不能")
            ) != any(x in evidence["text"] for x in ("不得", "禁止", "不能")):
                verdict = "可能存在逻辑矛盾"
        if not evidence and options.get("unknown") == "转人工复核":
            suggestion = "此声明缺少充分证据，已转人工复核。"
        rows.append(
            {
                "claim": claim,
                "verdict": verdict,
                "evidence": evidence,
                "suggestion": suggestion,
            }
        )
    if not rows:
        raise ValueError("请输入需要核验的回答")
    return {
        "name": answer[:55],
        "original": answer,
        "claims": rows,
        "corrected": "\n".join(
            r["suggestion"]
            + (
                f"〔{r['evidence']['name']} · {r['evidence']['source']}〕"
                if r["evidence"] and options.get("citations", True)
                else ""
            )
            for r in rows
        ),
        "warning": options.get("warn", True)
        and any(r["verdict"] != "与原文一致" for r in rows),
        "requiresReview": options.get("second", True),
        "status": "待复核"
        if any(r["verdict"] != "与原文一致" for r in rows)
        else "原文匹配",
    }
