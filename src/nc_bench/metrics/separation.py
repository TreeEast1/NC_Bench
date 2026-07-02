"""D7 因果/响应/后果分离（语义类，主要由 judge 评，规则给弱信号）。

适用 turn_type == 'event_chain'。规则弱信号：检查答案是否同时覆盖
"起因 / 响应 / 后果"三类线索词，作为 judge 不可用时的兜底。
真正判定建议用 judge（可在 llm_judge 增加 separation prompt，或并入 semantic_match）。
"""
from __future__ import annotations

import re

_CAUSE = re.compile(r"(caus|initiat|due to|fell|fall|damag|trigger)", re.I)
_RESPONSE = re.compile(r"(scram|switch|started|activat|respond|extinguish|isolat|shut)", re.I)
_CONSEQUENCE = re.compile(r"(no (radioactive|radiological)|release|exposure|consequence|result)", re.I)


def score_turn(parsed: dict, turn_type: str) -> dict:
    if turn_type != "event_chain":
        return {"applicable": False}
    txt = parsed.get("answer_text", "") or ""
    cause = bool(_CAUSE.search(txt))
    resp = bool(_RESPONSE.search(txt))
    cons = bool(_CONSEQUENCE.search(txt))
    covered = sum([cause, resp, cons])
    return {
        "applicable": True,
        "has_cause": cause,
        "has_response": resp,
        "has_consequence": cons,
        "coverage": covered / 3.0,        # 弱信号；judge 为准
    }
