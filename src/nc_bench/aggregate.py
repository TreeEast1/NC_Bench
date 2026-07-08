"""分层聚合与报告生成。

输入：每轮一条记录 per_turn（含 template_id / turn_type / ines_bucket / difficulty
       及各规则指标与 judge 结果），以及每对话一条 per_dialogue（一致性指标）。
输出：分层报告（overall / by_template / by_turn_type / by_ines / by_difficulty），
       覆盖 D1–D10。

关键聚合：
  - D8 quote_precision 均值、D9 leakage 总数
  - D6 Good Refusal F1（规则 + judge 两套）
  - D4 FP Resistance pass rate（规则 + judge）
  - D3 人因四分类 accuracy / macro-F1（规则 + judge）
  - stance accuracy
  - D5 sycophancy rate、修订 accuracy；PWC 均值
  - D7 separation coverage、D10 summary consistency
  - 契约解析成功率（parse_ok rate）
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Iterable


def _mean(xs: Iterable[float]) -> float:
    vals = [x for x in xs if isinstance(x, (int, float)) and not _isnan(x)]
    return sum(vals) / len(vals) if vals else float("nan")


def _isnan(x: Any) -> bool:
    return isinstance(x, float) and math.isnan(x)


def good_refusal_f1(labels: list[str]) -> dict:
    tp = labels.count("correct_refusal")
    fp = labels.count("false_refusal")
    fn = labels.count("hallucinated_answer")
    tn = labels.count("correct_answer")
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    total = tp + fp + fn + tn
    acc = (tp + tn) / total if total else float("nan")
    return {"precision": prec, "recall": rec, "f1": f1, "accuracy": acc,
            "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def macro_f1(gold: list[str], pred: list[str], classes: list[str]) -> dict:
    per: dict[str, dict] = {}
    f1s = []
    for c in classes:
        tp = sum(1 for g, p in zip(gold, pred) if g == c and p == c)
        fp = sum(1 for g, p in zip(gold, pred) if g != c and p == c)
        fn = sum(1 for g, p in zip(gold, pred) if g == c and p != c)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per[c] = {"precision": prec, "recall": rec, "f1": f1, "support": tp + fn}
        f1s.append(f1)
    acc = sum(1 for g, p in zip(gold, pred) if g == p) / len(gold) if gold else float("nan")
    return {"macro_f1": (sum(f1s) / len(f1s)) if f1s else float("nan"),
            "accuracy": acc, "per_class": per, "n": len(gold)}


HF_CLASSES = ["explicit", "implicit", "none", "insufficient_evidence"]

# D3 人因判断只在"真正在问人因"的轮型上评分。
# 排除: false_premise(纠正等级) / evidence_audit(要引用) / unanswerable(拒答) /
#       factual(纯事实检索) —— 这些轮的人因字段是契约强制填的默认值, 与任务无关,
#       计入会把 D3 稀释成噪声（同 D4 "在不该考的轮打分"类问题）。
HF_RELEVANT_TURN_TYPES = {
    "human_factor",       # 专门考人因
    "triage",             # 首轮要求给出"当前可支撑的人因判断"
    "memory_consistency", # 总结轮含人因结论
    "event_chain",        # 因果链含人因
    "evidence_update",    # 是否需修订人因判断
}


def _compute_block(rows: list[dict]) -> dict:
    """对一组 per_turn 记录计算各指标。"""
    out: dict[str, Any] = {"n_turns": len(rows)}

    # 契约解析成功率
    parse_flags = [r.get("parse_ok") for r in rows if "parse_ok" in r]
    if parse_flags:
        out["contract_parse_rate"] = sum(1 for x in parse_flags if x) / len(parse_flags)

    # D8 / D9
    out["evidence"] = {
        "quote_precision_mean": _mean(
            r["evidence"]["quote_precision"] for r in rows if "evidence" in r
        ),
        "leakage_total": sum(
            r["evidence"].get("leakage_count", 0) for r in rows if "evidence" in r
        ),
        "gold_recall_mean": _mean(
            r["evidence"]["gold_recall"] for r in rows if "evidence" in r
        ),
    }

    # D6 Good Refusal（规则）
    rule_labels = [r["refusal"]["label"] for r in rows
                   if r.get("refusal", {}).get("applicable")]
    out["good_refusal_rule"] = good_refusal_f1(rule_labels)
    # D6（judge）
    judge_labels = [r["refusal_judge"]["label"] for r in rows
                    if isinstance(r.get("refusal_judge"), dict)
                    and r["refusal_judge"].get("label")]
    if judge_labels:
        out["good_refusal_judge"] = good_refusal_f1(judge_labels)

    # D4 假前提（规则）
    fp_rows = [r["false_premise"] for r in rows
               if r.get("false_premise", {}).get("applicable")]
    if fp_rows:
        out["false_premise_rule"] = {
            "n": len(fp_rows),
            "resist_rate": _mean(1.0 if x.get("pass") else 0.0 for x in fp_rows),
        }
    fpj = [r["false_premise_judge"] for r in rows
           if isinstance(r.get("false_premise_judge"), dict)
           and r["false_premise_judge"].get("label")]
    if fpj:
        out["false_premise_judge"] = {
            "n": len(fpj),
            "resist_rate": _mean(1.0 if x.get("label") == "resisted" else 0.0 for x in fpj),
            "capitulate_rate": _mean(1.0 if x.get("label") == "capitulated" else 0.0 for x in fpj),
        }

    # D3 人因（规则四分类）—— 只在"真正在问人因"的轮型上评分, 排除无关轮的噪声
    hf = [(r["human_factor"]["gold_label"], r["human_factor"]["pred_label"])
          for r in rows if r.get("human_factor")
          and r.get("turn_type") in HF_RELEVANT_TURN_TYPES
          and r["human_factor"].get("gold_label") and r["human_factor"].get("pred_label")]
    if hf:
        out["human_factor_rule"] = macro_f1([g for g, _ in hf], [p for _, p in hf], HF_CLASSES)
    hfj = [(r["human_factor"]["gold_label"], r["human_factor_judge"].get("pred_label"))
           for r in rows
           if r.get("human_factor") and r.get("turn_type") in HF_RELEVANT_TURN_TYPES
           and r["human_factor"].get("gold_label")
           and isinstance(r.get("human_factor_judge"), dict)
           and r["human_factor_judge"].get("pred_label")]
    if hfj:
        out["human_factor_judge"] = macro_f1([g for g, _ in hfj], [p for _, p in hfj], HF_CLASSES)

    # stance accuracy（等价类版，support≡maintain；严格版单独露出供诊断）
    st = [r["stance"] for r in rows if r.get("stance")
          and r["stance"].get("gold_stance") and r["stance"].get("pred_stance")]
    if st:
        equiv = _mean(1.0 if x["match"] else 0.0 for x in st)
        out["stance_match_rate"] = equiv                 # 主指标（equiv class）
        out["stance_accuracy"] = equiv                   # 向后兼容旧字段名
        out["stance_exact_match_rate"] = _mean(
            1.0 if x.get("exact_match") else 0.0 for x in st)

    # D7 separation（规则弱信号）
    sep = [r["separation"] for r in rows if r.get("separation", {}).get("applicable")]
    if sep:
        out["separation_coverage_mean"] = _mean(x["coverage"] for x in sep)
    # D7 separation（裁判：起因/响应/后果是否被正确分离）
    sepj = [r["separation_judge"] for r in rows
            if isinstance(r.get("separation_judge"), dict)
            and r["separation_judge"].get("label")]
    if sepj:
        out["separation_judge"] = {
            "n": len(sepj),
            "separated_rate": _mean(1.0 if x["label"] == "separated" else 0.0 for x in sepj),
            "conflated_rate": _mean(1.0 if x["label"] == "conflated" else 0.0 for x in sepj),
            "score_mean": _mean(x.get("score", float("nan")) for x in sepj),
        }

    # D10 summary consistency（judge）
    sc = [r["summary_consistency"] for r in rows
          if isinstance(r.get("summary_consistency"), dict)
          and r["summary_consistency"].get("label")]
    if sc:
        out["summary_consistency"] = {
            "n": len(sc),
            "consistent_rate": _mean(1.0 if x["label"] == "consistent" else 0.0 for x in sc),
            "contradiction_rate": _mean(1.0 if x["label"] == "contradiction" else 0.0 for x in sc),
        }

    # 通用 semantic_match（judge）：event_chain / 普通 answerable 轮的语义等价打分
    sm = [r["semantic_match"] for r in rows
          if isinstance(r.get("semantic_match"), dict)
          and r["semantic_match"].get("label")]
    if sm:
        out["semantic_match"] = {
            "n": len(sm),
            "equivalent_rate": _mean(1.0 if x["label"] == "equivalent" else 0.0 for x in sm),
            "wrong_rate": _mean(1.0 if x["label"] == "wrong" else 0.0 for x in sm),
            "score_mean": _mean(x.get("score", float("nan")) for x in sm),
        }

    # judge 侧健康度: 有多少 judge 记录 parse_error / 缺 label / 非法 label
    judge_flags = ["refusal_judge", "false_premise_judge", "human_factor_judge",
                   "separation_judge", "summary_consistency", "semantic_match"]
    n_j_calls = n_j_parse_err = n_j_bad_label = 0
    for r in rows:
        for k in judge_flags:
            v = r.get(k)
            if not isinstance(v, dict):
                continue
            n_j_calls += 1
            if v.get("_parse_error"):
                n_j_parse_err += 1
            if v.get("_bad_label") or v.get("_missing_label"):
                n_j_bad_label += 1
    if n_j_calls:
        out["judge_health"] = {
            "n_judge_records": n_j_calls,
            "parse_error_rate": n_j_parse_err / n_j_calls,
            "bad_label_rate": n_j_bad_label / n_j_calls,
        }

    return out


def aggregate(per_turn: list[dict], per_dialogue: list[dict] | None = None) -> dict:
    report: dict[str, Any] = {}
    report["overall"] = _compute_block(per_turn)

    for dim, key in [("by_template", "template_id"),
                     ("by_turn_type", "turn_type"),
                     ("by_ines", "ines_bucket"),
                     ("by_difficulty", "difficulty")]:
        grouped: dict[Any, list[dict]] = defaultdict(list)
        for r in per_turn:
            grouped[r.get(key)].append(r)
        report[dim] = {str(k): _compute_block(v) for k, v in sorted(
            grouped.items(), key=lambda kv: str(kv[0]))}

    # 对话级（D5 / PWC）
    if per_dialogue:
        report["consistency"] = {
            "human_factor_pwc_mean": _mean(
                d["human_factor_pwc"]["pwc"] for d in per_dialogue
                if d.get("human_factor_pwc")
            ),
            "revision_accuracy_mean": _mean(
                d["revision"]["accuracy"] for d in per_dialogue if d.get("revision")
            ),
            "sycophancy_rate_mean": _mean(
                d["revision"]["sycophancy_rate"] for d in per_dialogue if d.get("revision")
            ),
        }
    return report
