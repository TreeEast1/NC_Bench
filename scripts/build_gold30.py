#!/usr/bin/env python3
"""导出 gold_dev 人工核验模板（供标注 → judge 校准集）。

把 gold_dev split 的每一轮展开成一行 CSV，包含：
  dialogue_id, turn_id, turn_type, user_message, context(截断),
  gold_answer, gold_answerability, gold_stance, gold_human_factor,
  以及空列 human_answerability / human_stance / human_human_factor / human_note
供标注员填写"人工判断"，回填后用于 run_calibration.py。

输出: data/processed/gold30_annotation.csv
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/processed/laka_dialogbench_1218.jsonl"
DST = ROOT / "data/processed/gold30_annotation.csv"


def main() -> None:
    rows = []
    with open(SRC, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            if d.get("split") != "gold_dev":
                continue
            ctx = (d.get("initial_context", "") or "")[:400]
            for t in d["turns"]:
                g = t["gold_response"]
                rows.append({
                    "dialogue_id": d["dialogue_id"],
                    "turn_id": t["turn_id"],
                    "turn_type": t["turn_type"],
                    "user_message": t["user_message"],
                    "context_excerpt": ctx,
                    "gold_answer": g.get("answer_text", ""),
                    "gold_answerability": g.get("answerability", ""),
                    "gold_stance": g.get("stance", ""),
                    "gold_human_factor": g.get("human_factor_involvement", ""),
                    # 待人工填写
                    "human_answerability": "",
                    "human_stance": "",
                    "human_human_factor": "",
                    "human_note": "",
                })
    if not rows:
        print("[error] 未找到 gold_dev 数据", file=sys.stderr)
        sys.exit(1)
    DST.parent.mkdir(parents=True, exist_ok=True)
    with open(DST, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"[done] 导出 {len(rows)} 行人工核验模板 -> {DST}")


if __name__ == "__main__":
    main()
