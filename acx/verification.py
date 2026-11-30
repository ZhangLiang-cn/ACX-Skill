"""Evidence alignment built on retrieved text. Lexical agreement is explicitly bounded."""
import re
from .knowledge import search, tokens


def statements(text):
    return [s.strip() for s in re.split(r"[。！？!?\n]+|(?<=\D)\.(?:\s+|$)", text) if s.strip()]


def normalized(text):
    return re.sub(r"[\s。，,.；;：:]", "", text.lower())


def verify(store, answer, kb="", options=None):
    options = options or store.config("verify")
    threshold = float(options.get("coverage", 75))/100
    rows = []
    for claim in statements(answer)[:64]:
        candidates = search(store, claim, kb, limit=8)
        best = None
        words = set(tokens(claim))
        for hit in candidates:
            for sentence in statements(hit["text"]):
                overlap = len(words & set(tokens(sentence)))/max(1,len(words))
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
            elif numbers(claim) and numbers(sentence) and numbers(claim) != numbers(sentence):
                verdict, suggestion = "数字或日期冲突", sentence
            else:
                verdict, suggestion = "需独立复核", sentence
        rows.append({"claim": claim, "verdict": verdict, "evidence": evidence, "suggestion": suggestion})
    if not rows:
        raise ValueError("请输入需要核验的回答")
    return {"name": answer[:55], "original": answer, "claims": rows, "corrected": "\n".join(
        r["suggestion"] + (f'〔{r["evidence"]["name"]} · {r["evidence"]["source"]}〕' if r["evidence"] else "") for r in rows),
        "status": "待复核" if any(r["verdict"] != "与原文一致" for r in rows) else "原文匹配"}
