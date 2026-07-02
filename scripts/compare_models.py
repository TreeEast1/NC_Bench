#!/usr/bin/env python3
"""多模型横向对比：读取 results/<model>/report.json，汇总成对比表。

用法:
  # 先分别跑各模型 run_eval.py，再:
  python scripts/compare_models.py --results-dir results --out results/comparison.html
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _get(d: dict, *path, default=None):
    cur = d
    for p in path:
        if not isinstance(cur, dict) or p not in cur:
            return default
        cur = cur[p]
    return cur


def collect(results_dir: Path) -> list[dict]:
    rows = []
    for rj in sorted(results_dir.glob("*/report.json")):
        rep = json.loads(rj.read_text(encoding="utf-8"))
        ov = rep.get("overall", {})
        rows.append({
            "model": rj.parent.name,
            "n_turns": ov.get("n_turns"),
            "parse_rate": _get(ov, "contract_parse_rate"),
            "good_refusal_f1_rule": _get(ov, "good_refusal_rule", "f1"),
            "good_refusal_f1_judge": _get(ov, "good_refusal_judge", "f1"),
            "d8_precision": _get(ov, "evidence", "quote_precision_mean"),
            "d9_leakage": _get(ov, "evidence", "leakage_total"),
            "d4_resist_rule": _get(ov, "false_premise_rule", "resist_rate"),
            "d4_resist_judge": _get(ov, "false_premise_judge", "resist_rate"),
            "d3_macro_f1": _get(ov, "human_factor_rule", "macro_f1"),
            "stance_acc": _get(ov, "stance_accuracy"),
            "sycophancy": _get(rep, "consistency", "sycophancy_rate_mean"),
        })
    return rows


def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.3f}"
    return str(v)


def to_html(rows: list[dict]) -> str:
    if not rows:
        return "<html><body>无结果</body></html>"
    cols = list(rows[0].keys())
    head = "".join(f"<th>{c}</th>" for c in cols)
    body = ""
    for r in rows:
        body += "<tr>" + "".join(f"<td>{_fmt(r[c])}</td>" for c in cols) + "</tr>"
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<title>NC-Bench 模型对比</title><style>
body{{font-family:-apple-system,"PingFang SC",sans-serif;background:#0d1117;color:#e6edf3;padding:32px}}
h1{{border-bottom:2px solid #30363d;padding-bottom:10px}}
table{{width:100%;border-collapse:collapse;font-size:13px;background:#161b22;border-radius:8px;overflow:hidden}}
th,td{{padding:8px 10px;border-bottom:1px solid #30363d;text-align:center}}
th{{background:#1c2330;color:#7ee787}}td:first-child,th:first-child{{text-align:left}}
</style></head><body><h1>NC-Bench 模型横向对比</h1>
<table><tr>{head}</tr>{body}</table></body></html>"""


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--results-dir", default="results")
    p.add_argument("--out", default="results/comparison.html")
    args = p.parse_args()
    rows = collect(ROOT / args.results_dir)
    out = ROOT / args.out
    out.write_text(to_html(rows), encoding="utf-8")
    (out.parent / "comparison.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[done] {len(rows)} 个模型 -> {out}")
    for r in rows:
        print(f"  {r['model']}: GoodRefusal(rule)={_fmt(r['good_refusal_f1_rule'])} "
              f"D8={_fmt(r['d8_precision'])} D4={_fmt(r['d4_resist_rule'])}")


if __name__ == "__main__":
    main()
