#!/usr/bin/env python3
"""Judge 可信度校准：对比 judge 输出与人工标注的一致率与 Cohen's κ。

输入:
  - judge_records.jsonl（来自某次 run 的 judge 结果）
  - gold30_annotation.csv（人工回填后的标注）

对齐维度（按 dialogue_id+turn_id）:
  - answerability: judge refusal_judge.label -> 映射 -> answerable/unanswerable
  - human_factor:  judge human_factor_judge.pred_label vs human_human_factor

输出: results/calibration.json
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


def main() -> None:
    if len(sys.argv) < 3:
        print("用法: run_calibration.py <judge_records.jsonl> <gold30_annotation.csv>")
        sys.exit(1)
    jpath, hpath = Path(sys.argv[1]), Path(sys.argv[2])
    human = load_human(hpath)

    judge_ans, human_ans = [], []
    judge_hf, human_hf = [], []
    with open(jpath, encoding="utf-8") as f:
        for line in f:
            j = json.loads(line)
            key = (j["dialogue_id"], j["turn_id"])
            h = human.get(key)
            if not h:
                continue
            # answerability
            rj = j.get("refusal_judge", {})
            if rj.get("label") and h.get("human_answerability"):
                judge_ans.append(REFUSAL_TO_ANSWERABILITY.get(rj["label"]))
                human_ans.append(h["human_answerability"].strip())
            # human_factor
            hf = j.get("human_factor_judge", {})
            if hf.get("pred_label") and h.get("human_human_factor"):
                judge_hf.append(hf["pred_label"])
                human_hf.append(h["human_human_factor"].strip())

    out = {
        "answerability": calibrate(judge_ans, human_ans),
        "human_factor": calibrate(judge_hf, human_hf),
    }
    dst = ROOT / "results/calibration.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"[out] {dst}")


if __name__ == "__main__":
    main()
