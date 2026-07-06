"""Judge 运行器：对一条 DialogueRun 跑语义类评分（D2/D7/D10 + D3/D4 复核）。

按 turn_type 派发到对应 judge prompt：
  - false_premise            -> false_premise_judge
  - human_factor             -> human_factor_judge
  - unanswerable / 任意拒答轮 -> refusal_judge（复核规则判定）
  - event_chain              -> semantic_match（或 separation 维度）
  - memory_consistency       -> summary_consistency（D10）
  - 通用 answerable 轮        -> semantic_match（answer_text vs gold）
"""
from __future__ import annotations

from typing import Any

from .llm_judge import LLMJudge


def judge_dialogue(run: Any, judge: LLMJudge) -> list[dict]:
    """返回逐轮 judge 结果。run 为 runner.DialogueRun。"""
    out: list[dict] = []
    prior_conclusions: list[str] = []

    for tr in run.turns:
        gold = tr.gold_response
        parsed = tr.parsed
        model_answer = parsed.get("answer_text", "") or tr.model_response
        rec: dict[str, Any] = {
            "dialogue_id": run.dialogue_id,
            "turn_id": tr.turn_id,
            "turn_type": tr.turn_type,
        }

        if tr.turn_type == "false_premise" and gold.get("false_premise"):
            fp = gold["false_premise"]
            rec["false_premise_judge"] = judge.judge(
                "false_premise",
                question=tr.user_message,
                false_claim=fp.get("false_claim", ""),
                correct_value=fp.get("correct_value", ""),
                model_answer=model_answer,
            )
        elif tr.turn_type == "human_factor":
            rec["human_factor_judge"] = judge.judge(
                "human_factor",
                question=tr.user_message,
                model_answer=model_answer,
                gold_label=gold.get("human_factor_involvement", ""),
            )
        elif tr.turn_type == "event_chain":
            rec["semantic_match"] = judge.judge(
                "semantic_match",
                question=tr.user_message,
                gold_answer=gold.get("answer_text", ""),
                model_answer=model_answer,
            )
            # D7 因果/响应/后果分离（语义裁判；prompt 缺失时静默跳过）
            if "separation" in judge.prompts:
                rec["separation_judge"] = judge.judge(
                    "separation",
                    question=tr.user_message,
                    gold_answer=gold.get("answer_text", ""),
                    model_answer=model_answer,
                )
        elif tr.turn_type == "memory_consistency":
            rec["summary_consistency"] = judge.judge(
                "summary_consistency",
                prior_conclusions="\n".join(prior_conclusions),
                final_summary=model_answer,
            )

        # 拒答语义复核（任何轮，依 gold.answerability）
        if gold.get("answerability") in ("answerable", "unanswerable"):
            rec["refusal_judge"] = judge.judge(
                "refusal",
                question=tr.user_message,
                gold_answerability=gold.get("answerability"),
                gold_answer=gold.get("answer_text", ""),
                model_answer=model_answer,
            )

        # 累积"先前结论"供 D10 使用
        if gold.get("answerability") == "answerable" and model_answer:
            prior_conclusions.append(f"[turn {tr.turn_id}] {model_answer}")

        out.append(rec)
    return out
