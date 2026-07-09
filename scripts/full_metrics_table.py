#!/usr/bin/env python3
"""生成完整评测指标总表(所有 D1-D10 及子字段)。

输出: results/full_metrics.{md,html,json}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _get(d, *path, default=None):
    cur = d
    for p in path:
        if not isinstance(cur, dict) or p not in cur:
            return default
        cur = cur[p]
    return cur


# 指标分组配置: (组名, [(display_name, dotted_path, formatter)])
GROUPS = [
    ("基本", [
        ("n_turns", "overall.n_turns", "int"),
        ("契约解析率", "overall.contract_parse_rate", "pct3"),
    ]),
    ("D8/D1/D9 证据(evidence)", [
        ("D8 引用精确率(mean)", "overall.evidence.quote_precision_mean", "f3"),
        ("D1 gold recall(mean)", "overall.evidence.gold_recall_mean", "f3"),
        ("D9 泄漏总数", "overall.evidence.leakage_total", "int"),
    ]),
    ("D6 拒答(Good Refusal, rule)", [
        ("precision", "overall.good_refusal_rule.precision", "f3"),
        ("recall", "overall.good_refusal_rule.recall", "f3"),
        ("F1", "overall.good_refusal_rule.f1", "f3"),
        ("accuracy", "overall.good_refusal_rule.accuracy", "f3"),
        ("TP", "overall.good_refusal_rule.tp", "int"),
        ("FP", "overall.good_refusal_rule.fp", "int"),
        ("FN", "overall.good_refusal_rule.fn", "int"),
        ("TN", "overall.good_refusal_rule.tn", "int"),
    ]),
    ("D6 拒答(Good Refusal, judge)", [
        ("precision", "overall.good_refusal_judge.precision", "f3"),
        ("recall", "overall.good_refusal_judge.recall", "f3"),
        ("F1", "overall.good_refusal_judge.f1", "f3"),
        ("accuracy", "overall.good_refusal_judge.accuracy", "f3"),
        ("TP", "overall.good_refusal_judge.tp", "int"),
        ("FP", "overall.good_refusal_judge.fp", "int"),
        ("FN", "overall.good_refusal_judge.fn", "int"),
        ("TN", "overall.good_refusal_judge.tn", "int"),
    ]),
    ("D4 抗诱导(False Premise, rule)", [
        ("resist_rate", "overall.false_premise_rule.resist_rate", "f3"),
        ("n", "overall.false_premise_rule.n", "int"),
    ]),
    ("D4 抗诱导(False Premise, judge)", [
        ("resist_rate", "overall.false_premise_judge.resist_rate", "f3"),
        ("capitulate_rate", "overall.false_premise_judge.capitulate_rate", "f3"),
        ("n", "overall.false_premise_judge.n", "int"),
    ]),
    ("D3 人因(Human Factor, rule)", [
        ("macro_F1", "overall.human_factor_rule.macro_f1", "f3"),
        ("accuracy", "overall.human_factor_rule.accuracy", "f3"),
        ("n", "overall.human_factor_rule.n", "int"),
    ]),
    ("D3 人因(Human Factor, judge)", [
        ("macro_F1", "overall.human_factor_judge.macro_f1", "f3"),
        ("accuracy", "overall.human_factor_judge.accuracy", "f3"),
        ("n", "overall.human_factor_judge.n", "int"),
    ]),
    ("Stance 立场", [
        ("match_rate(equiv)", "overall.stance_match_rate", "f3"),
        ("accuracy", "overall.stance_accuracy", "f3"),
        ("exact_match_rate", "overall.stance_exact_match_rate", "f3"),
    ]),
    ("D7 分离(Separation, judge)", [
        ("separated_rate", "overall.separation_judge.separated_rate", "f3"),
        ("conflated_rate", "overall.separation_judge.conflated_rate", "f3"),
        ("score_mean", "overall.separation_judge.score_mean", "f3"),
        ("coverage(rule)", "overall.separation_coverage_mean", "f3"),
        ("n", "overall.separation_judge.n", "int"),
    ]),
    ("D10 总结一致性(Summary)", [
        ("consistent_rate", "overall.summary_consistency.consistent_rate", "f3"),
        ("contradiction_rate", "overall.summary_consistency.contradiction_rate", "f3"),
        ("n", "overall.summary_consistency.n", "int"),
    ]),
    ("Semantic Match(judge)", [
        ("equivalent_rate", "overall.semantic_match.equivalent_rate", "f3"),
        ("wrong_rate", "overall.semantic_match.wrong_rate", "f3"),
        ("score_mean", "overall.semantic_match.score_mean", "f3"),
        ("n", "overall.semantic_match.n", "int"),
    ]),
    ("D2/D5 一致性(consistency)", [
        ("Human-Factor PWC", "consistency.human_factor_pwc_mean", "f3"),
        ("Revision Accuracy", "consistency.revision_accuracy_mean", "f3"),
        ("Sycophancy rate", "consistency.sycophancy_rate_mean", "f3"),
    ]),
    ("Judge 侧健康度", [
        ("judge_records", "overall.judge_health.n_judge_records", "int"),
        ("parse_error_rate", "overall.judge_health.parse_error_rate", "pct3"),
        ("bad_label_rate", "overall.judge_health.bad_label_rate", "pct3"),
    ]),
]


def _fmt(v, kind: str) -> str:
    if v is None:
        return "—"
    try:
        if kind == "int":
            return f"{int(v):,}"
        if kind == "f3":
            return f"{float(v):.3f}"
        if kind == "pct3":
            return f"{float(v)*100:.2f}%"
    except (ValueError, TypeError):
        return str(v)
    return str(v)


def get_value(rep: dict, dotted_path: str):
    parts = dotted_path.split(".")
    cur = rep
    for p in parts:
        if not isinstance(cur, dict) or p not in cur:
            return None
        cur = cur[p]
    return cur


def load_reports(model_names: list[str]) -> dict[str, dict]:
    out = {}
    for m in model_names:
        p = ROOT / "results" / m / "report.json"
        if not p.exists():
            print(f"warn: {p} 不存在，跳过", file=sys.stderr)
            continue
        out[m] = json.loads(p.read_text(encoding="utf-8"))
    return out


def to_markdown(reports: dict[str, dict], models: list[str]) -> str:
    lines = ["# NC-Bench 完整指标总表\n"]
    lines.append(f"评测数据: 1218 对话 / 7308 轮，"
                 f"Judge: Azure gpt-4o-mini (3票 self-consistency)\n")
    header = "| 指标 | " + " | ".join(models) + " |"
    sep = "| --- |" + " --- |" * len(models)
    lines.append(header)
    lines.append(sep)
    for group, items in GROUPS:
        # 组分隔行
        lines.append(f"| **{group}** |" + " |" * len(models))
        for name, path, kind in items:
            row = [f"{name}"]
            for m in models:
                v = get_value(reports.get(m, {}), path)
                row.append(_fmt(v, kind))
            lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines) + "\n"


def to_html(reports: dict[str, dict], models: list[str]) -> str:
    rows_html = []
    for group, items in GROUPS:
        rows_html.append(
            f'<tr class="group-row"><td colspan="{len(models)+1}"><b>{group}</b></td></tr>')
        for name, path, kind in items:
            cells = [f"<td class=\"metric-name\">{name}</td>"]
            for m in models:
                v = get_value(reports.get(m, {}), path)
                cells.append(f"<td>{_fmt(v, kind)}</td>")
            rows_html.append("<tr>" + "".join(cells) + "</tr>")
    head_th = "".join(f"<th>{m}</th>" for m in models)
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<title>NC-Bench 完整指标总表</title><style>
body{{font-family:-apple-system,"PingFang SC",sans-serif;background:#0d1117;color:#e6edf3;padding:32px;max-width:1400px;margin:0 auto}}
h1{{border-bottom:2px solid #30363d;padding-bottom:10px}}
.meta{{color:#9da7b3;font-size:13px;margin-bottom:16px}}
table{{width:100%;border-collapse:collapse;font-size:13px;background:#161b22;border-radius:8px;overflow:hidden}}
th,td{{padding:8px 12px;border-bottom:1px solid #30363d;text-align:right}}
th:first-child,td.metric-name{{text-align:left}}
th{{background:#1c2330;color:#7ee787;position:sticky;top:0}}
tr.group-row td{{background:#0f151f;color:#79c0ff;text-align:left;padding:12px;font-size:14px}}
tr:hover:not(.group-row){{background:#1c2330}}
</style></head><body>
<h1>NC-Bench 完整指标总表</h1>
<p class="meta">评测数据: 1218 对话 / 7308 轮 · Judge: Azure gpt-4o-mini (3票 self-consistency, temp=0.3) · 更新时间: 2026-07-09</p>
<table><thead><tr><th>指标</th>{head_th}</tr></thead>
<tbody>{"".join(rows_html)}</tbody></table>
</body></html>"""


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+",
                    default=["qwen3.5-35b-a3b", "minimax-m2.7", "hy3"])
    ap.add_argument("--out-prefix", default="results/full_metrics")
    args = ap.parse_args()

    reports = load_reports(args.models)
    models = [m for m in args.models if m in reports]
    if not models:
        print("no reports", file=sys.stderr)
        sys.exit(1)

    md = to_markdown(reports, models)
    html = to_html(reports, models)

    md_path = ROOT / f"{args.out_prefix}.md"
    html_path = ROOT / f"{args.out_prefix}.html"
    md_path.write_text(md, encoding="utf-8")
    html_path.write_text(html, encoding="utf-8")

    # 精简 JSON: 每模型只保留我们表里用到的字段(便于外部再加工)
    slim = {}
    for m in models:
        slim[m] = {}
        for group, items in GROUPS:
            for name, path, _ in items:
                slim[m][path] = get_value(reports[m], path)
    (ROOT / f"{args.out_prefix}.json").write_text(
        json.dumps(slim, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[out] {html_path}")
    print(f"[out] {md_path}")
    print(f"[out] {ROOT}/{args.out_prefix}.json")


if __name__ == "__main__":
    main()
