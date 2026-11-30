"""Evidence alignment with conservative, source-consensus-based auto-correction."""

import re

from .knowledge import search, tokens


def statements(text):
    return [
        value.strip()
        for value in re.split(r"[。！？!?\n]+|(?<=\D)\.(?:\s+|$)", text)
        if value.strip()
    ]


def normalized(text):
    return re.sub(r"[\s。，,.；;：:]", "", text.lower())


def _skeleton(text):
    return re.sub(r"\d+(?:\.\d+)?", "#", normalized(text))


def _numbers(text):
    return re.findall(r"\d+(?:\.\d+)?", text)


def _score(claim, sentence):
    claim_terms = set(tokens(claim))
    sentence_terms = set(tokens(sentence))
    if not claim_terms or not sentence_terms:
        return 0.0
    overlap = len(claim_terms & sentence_terms)
    recall = overlap / len(claim_terms)
    precision = overlap / len(sentence_terms)
    return 1.0 if normalized(claim) == normalized(sentence) else (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )


def verify(store, answer, kb="", options=None):
    options = options if options is not None else store.config("verify")
    threshold = min(
        1,
        max(
            0.1,
            float(options.get("coverage", 75)) / 100
            + {"宽松": -0.1, "标准": 0, "严格": 0.1}.get(
                options.get("strictness"), 0
            ),
        ),
    )
    min_sources = max(2, min(5, int(options.get("correctMinSources", 2))))
    min_score = max(0, min(100, int(options.get("correctMinScore", 90)))) / 100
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
        for round_index in range(int(options.get("rounds", 1))):
            if candidates and any(
                normalized(claim) in normalized(hit["text"]) for hit in candidates
            ):
                break
            supplemental = search(
                store,
                re.sub(r"\d+", "", claim),
                kb,
                mode="BM25",
                limit=8 * (round_index + 1),
            )
            seen = {(hit["document"], hit["chunk"]) for hit in candidates}
            candidates.extend(
                hit
                for hit in supplemental
                if (hit["document"], hit["chunk"]) not in seen
            )

        evidence_rows = []
        for hit in candidates:
            for sentence in statements(hit["text"]):
                evidence_rows.append(
                    {
                        "sentence": sentence,
                        "hit": hit,
                        "score": _score(claim, sentence),
                    }
                )

        best = max(
            evidence_rows,
            key=lambda row: (
                normalized(claim) == normalized(row["sentence"]),
                row["score"],
            ),
            default=None,
        )
        verdict = "证据不足"
        evidence = None
        suggestion = "现有知识库不足以确认该声明。"
        evidence_score = round(best["score"] * 100) if best else 0
        independent_sources = 0
        source_names = []
        source_conflict = False
        auto_correct_eligible = False

        if best and best["score"] >= threshold:
            sentence = best["sentence"]
            best_hit = best["hit"]
            matching_sources = [
                row
                for row in evidence_rows
                if row["score"] >= threshold
                and normalized(row["sentence"]) == normalized(sentence)
            ]
            independent_sources = len(
                {row["hit"]["document"] for row in matching_sources}
            )
            source_names = list(
                dict.fromkeys(row["hit"]["name"] for row in matching_sources)
            )
            source_conflict = any(
                row["score"] >= threshold
                and row["hit"]["document"] != best_hit["document"]
                and _skeleton(row["sentence"]) == _skeleton(sentence)
                and normalized(row["sentence"]) != normalized(sentence)
                for row in evidence_rows
            )
            evidence = {**best_hit, "text": sentence}
            claim_numbers = _numbers(claim)
            evidence_numbers = _numbers(sentence)

            if source_conflict:
                verdict = "来源间冲突"
                suggestion = "不同来源对同一事实给出了不同表述，请核对版本、日期和适用范围。"
            elif normalized(claim) == normalized(sentence):
                verdict = "与原文一致"
                suggestion = sentence
            elif claim_numbers and evidence_numbers and claim_numbers != evidence_numbers:
                verdict = "数字或日期冲突"
                suggestion = sentence
            else:
                verdict = "需独立复核"
                suggestion = sentence

            if quotes and not all(
                quote.replace(" ", "")
                in f"{evidence['name']}·{evidence['source']}".replace(" ", "")
                for quote in quotes
            ):
                verdict = "引用位置不符"
            elif verdict == "需独立复核" and any(
                word in claim for word in ("不得", "禁止", "不能")
            ) != any(word in evidence["text"] for word in ("不得", "禁止", "不能")):
                verdict = "可能存在逻辑矛盾"

            # A numeric/date correction is automatic only when independent documents
            # agree on the same replacement and the lexical evidence score clears
            # the configured threshold. This score is a heuristic, not a probability.
            auto_correct_eligible = (
                verdict == "数字或日期冲突"
                and not source_conflict
                and independent_sources >= min_sources
                and evidence_score >= min_score * 100
            )

        rows.append(
            {
                "claim": claim,
                "verdict": verdict,
                "evidence": evidence,
                "suggestion": suggestion,
                "evidenceScore": evidence_score,
                "independentSources": independent_sources,
                "sourceNames": source_names,
                "autoCorrectEligible": auto_correct_eligible,
            }
        )

    if not rows:
        raise ValueError("请输入需要核验的回答")

    needs_correction = any(row["autoCorrectEligible"] for row in rows)
    safe_to_correct = needs_correction and all(
        row["verdict"] == "与原文一致" or row["autoCorrectEligible"]
        for row in rows
    )
    if safe_to_correct:
        correction_reason = "所有待修正的数字或日期声明均达到独立来源数和证据匹配度门槛。"
    elif any(row["verdict"] == "来源间冲突" for row in rows):
        correction_reason = "检测到来源间冲突，禁止自动选择其中一个版本。"
    elif needs_correction:
        correction_reason = "回答中仍有未达到自动修正条件的声明，整段修正已阻止。"
    else:
        correction_reason = "没有获得足够独立证据支持的可自动修正声明。"

    return {
        "name": answer[:55],
        "original": answer,
        "claims": rows,
        "corrected": "\n".join(
            row["suggestion"]
            + (
                f"〔{row['evidence']['name']} · {row['evidence']['source']}〕"
                if row["evidence"] and options.get("citations", True)
                else ""
            )
            for row in rows
        ),
        "warning": options.get("warn", True)
        and any(row["verdict"] != "与原文一致" for row in rows),
        "requiresReview": options.get("second", True),
        "status": "待复核"
        if any(row["verdict"] != "与原文一致" for row in rows)
        else "原文匹配",
        "safeToAutoCorrect": safe_to_correct,
        "autoCorrectionReason": correction_reason,
        "autoCorrectionPolicy": {
            "minimumIndependentSources": min_sources,
            "minimumEvidenceScore": round(min_score * 100),
            "scoreType": "规则匹配度，非统计概率",
        },
    }
