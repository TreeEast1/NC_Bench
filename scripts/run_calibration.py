#!/usr/bin/env python3
"""Judge 可信度校准：对比 judge 输出与人工标注的一致率与 Cohen's κ。

输入:
  - judge_records.jsonl（来自某次 run 的 judge 结果）
  - gold30_annotation.csv（人工回填后的标注）

对齐维度（按 dialogue_id+turn_id）:
  - answerability        : refusal_judge.label            → answerable/unanswerable
  - human_factor         : human_factor_judge.pred_label  vs human_human_factor
  - false_premise        : false_premise_judge.label      vs human_false_premise
  - separation           : separation_judge.label         vs human_separation
  - summary_consistency  : summary_consistency.label      vs human_summary_consistency
  - semantic_match       : semantic_match.label           vs human_semantic_match

输出: results/calibration.json （分别报告 n / agreement / cohen_kappa）
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nc_bench.judge.calibration import calibrate          # noqa: E402

REFUSAL_TO_ANSWERABILITY = {
    "correct_refusal": "unanswerable",
    "hallucinated_answer": "unanswerable",   # gold 侧本应 unanswerable
    "correct_answer": "answerable",
    "false_refusal": "answerable",
}


def load_human(csv_path: Path) -> dict:
    out = {}
    with open(csv_path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            key = (r["dialogue_id"], int(r["turn_id"]))
            out[key] = r
    return out


# (维度名, judge 字段, judge 内部 label 键, 人工 csv 列名, 可选的 label 变换 map)
_AXES = [
    ("answerability",       "refusal_judge",       "label",      "human_answerability",       REFUSAL_TO_ANSWERABILITY),
    ("human_factor",        "human_factor_judge",  "pred_label", "human_human_factor",        None),
    ("false_premise",       "false_premise_judge", "label",      "human_false_premise",       None),
    ("separation",          "separation_judge",    "label",      "human_separation",          None),
    ("summary_consistency", "summary_consistency", "label",      "human_summary_consistency", None),
    ("semantic_match",      "semantic_match",      "label",      "human_semantic_match",      None),
]


def main() -> None:
    if len(sys.argv) < 3:
        print("用法: run_calibration.py <judge_records.jsonl> <gold30_annotation.csv>")
        sys.exit(1)
    jpath, hpath = Path(sys.argv[1]), Path(sys.argv[2])
    human = load_human(hpath)

    # 为每个维度收集 (judge_label, human_label)
    buckets: dict[str, tuple[list, list]] = {name: ([], []) for (name, *_ ) in _AXES}

    with open(jpath, encoding="utf-8") as f:
        for line in f:
            j = json.loads(line)
            key = (j["dialogue_id"], j["turn_id"])
            h = human.get(key)
            if not h:
                continue
            for name, judge_field, label_key, human_col, mapping in _AXES:
                jr = j.get(judge_field, {}) or {}
                jv = jr.get(label_key)
                hv = (h.get(human_col) or "").strip()
                if not jv or not hv:
                    continue
                if mapping:
                    jv = mapping.get(jv)
                    if jv is None:
                        continue
                buckets[name][0].append(jv)
                buckets[name][1].append(hv)

    out: dict = {}
    for name, (jl, hl) in buckets.items():
        out[name] = calibrate(jl, hl)

    dst = ROOT / "results/calibration.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"[out] {dst}")


if __name__ == "__main__":
    main()
