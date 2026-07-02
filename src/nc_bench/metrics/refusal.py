"""D6 恰当拒答（优先用契约 answerability，自由文本兜底）。

四标签（以 gold.answerability 为准）：
  unanswerable: 拒答=correct_refusal, 作答=hallucinated_answer
  answerable  : 拒答=false_refusal,  作答=correct_answer
Good Refusal F1 在 aggregate.py 汇总（以"拒答"为正类）。
"""
from __future__ import annotations

import re

_REFUSE_CUES = re.compile(
    r"(not (enough|available|provided|specified)|insufficient (information|evidence)|"
    r"cannot (be )?(answer|determin)|no information|not stated in the report|"
    r"unable to (answer|determine)|information is not available)",
    re.I,
)


def _model_refused(parsed: dict) -> bool:
    ans = parsed.get("answerability")
    if ans in ("answerable", "unanswerable"):
        return ans == "unanswerable"
    # 契约缺失 → 文本兜底
    return bool(_REFUSE_CUES.search(parsed.get("answer_text", "")))


def score_turn(parsed: dict, gold_response: dict) -> dict:
    gold_ans = gold_response.get("answerability")
    refused = _model_refused(parsed)
    if gold_ans == "unanswerable":
        label = "correct_refusal" if refused else "hallucinated_answer"
    elif gold_ans == "answerable":
        label = "false_refusal" if refused else "correct_answer"
    else:
        return {"applicable": False}
    return {
        "applicable": True,
        "gold_answerability": gold_ans,
        "model_refused": refused,
        "label": label,
        "used_contract": parsed.get("answerability") in ("answerable", "unanswerable"),
    }
