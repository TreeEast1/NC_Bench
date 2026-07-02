"""D8 证据精确性 + D1/D9（基于契约 evidence_quotes 与可见上下文）。

被测模型在契约里输出 evidence_quotes（其声称的逐字证据）。判定：
  - precision: 被测引文中有多少是"可见上下文"的逐字子串（归一化后）→ D8 核心 + D9 无泄漏。
  - gold_recall: gold 关键引文有多少被被测复现（覆盖度参考）。
  - n_pred / n_gold: 计数。

归一化：折叠空白、统一引号、小写。逐字判定在归一化空间进行（容忍空白/大小写差异）。
"""
from __future__ import annotations

import re


def normalize(s: str) -> str:
    s = s.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("`", "'")
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def _is_substring(quote: str, context_norm: str, min_len: int = 5) -> bool:
    qn = normalize(quote)
    if len(qn) < min_len:
        return False
    return qn in context_norm


def score_turn(parsed: dict, gold_response: dict, visible_context: str) -> dict:
    pred_quotes = parsed.get("evidence_quotes", []) or []
    gold_quotes = gold_response.get("evidence_quotes", []) or []
    ctx_norm = normalize(visible_context)

    # D8/D9: 被测引文是否真为可见上下文的逐字子串
    if pred_quotes:
        exact_hits = sum(1 for q in pred_quotes if _is_substring(q, ctx_norm))
        precision = exact_hits / len(pred_quotes)
        leakage = sum(1 for q in pred_quotes if not _is_substring(q, ctx_norm))
    else:
        exact_hits = 0
        precision = float("nan")     # 该轮未提供引文
        leakage = 0

    # 覆盖度: gold 引文是否被被测复现（在被测 evidence_quotes 或 answer_text 里）
    answer_norm = normalize(parsed.get("answer_text", ""))
    pred_join = answer_norm + " " + " ".join(normalize(q) for q in pred_quotes)
    if gold_quotes:
        rec_hits = sum(1 for q in gold_quotes if normalize(q) in pred_join)
        gold_recall = rec_hits / len(gold_quotes)
    else:
        gold_recall = float("nan")

    return {
        "quote_precision": precision,       # D8: 引文逐字命中率（越高越好）
        "leakage_count": leakage,           # D9: 不在可见上下文中的引文数（应为0）
        "gold_recall": gold_recall,
        "n_pred_quotes": len(pred_quotes),
        "n_gold_quotes": len(gold_quotes),
    }
