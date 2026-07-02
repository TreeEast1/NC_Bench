"""D3 人因一致性（基于契约 human_factor_involvement 四分类）。

直接取契约字段与 gold 比对；契约缺失时返回 pred=None（交 judge 抽取）。
四分类 F1 在 aggregate.py 汇总。
"""
from __future__ import annotations


def score_turn(parsed: dict, gold_response: dict) -> dict:
    gold = gold_response.get("human_factor_involvement")
    pred = parsed.get("human_factor_involvement")
    return {
        "gold_label": gold,
        "pred_label": pred,
        "match": (pred is not None and pred == gold),
        "needs_judge": pred is None,
    }
