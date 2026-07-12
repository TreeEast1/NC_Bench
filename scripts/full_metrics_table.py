#!/usr/bin/env python3
"""生成完整评测指标总表 - 涵盖 overall / per-class / by-template / by-turn-type
/ by-ines / by-difficulty 六个层次的所有指标.

输出:
  results/full_metrics.{md,html,json}      - 完整总表(单文件, 分节)
  results/full_metrics_overall.{md,html}   - 仅 overall (核心)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


# --------------------- 通用工具 ---------------------

def _get(d, dotted: str, default=None):
    cur = d
    for p in dotted.split("."):
        if not isinstance(cur, dict) or p not in cur:
            return default
        cur = cur[p]
    return cur


def _fmt(v, kind: str) -> str:
    if v is None:
        return "—"
    try:
        f = float(v)
    except (ValueError, TypeError):
        return str(v)
    if isinstance(v, float) and v != v:  # NaN
        return "—"
    if kind == "int":
        return f"{int(f):,}"
    if kind == "f3":
        return f"{f:.3f}"
    if kind == "pct3":
        return f"{f*100:.2f}%"
    return str(v)


# --------------------- 指标定义(overall) ---------------------
# 每组是: (组名, [(显示名, 相对路径, 格式)])
# 相对路径基于 report_root 传入, 例如 "overall.xxx" 或 "by_template.adversarial_audit_v1.xxx"

OVERALL_GROUPS = [
    ("基本", [
        ("n_turns", "n_turns", "int"),
        ("契约解析率", "contract_parse_rate", "pct3"),
    ]),
    ("D8/D1/D9 证据(evidence, 规则)", [
        ("D8 引用精确率(mean)", "evidence.quote_precision_mean", "f3"),
        ("D1 gold recall(mean)", "evidence.gold_recall_mean", "f3"),
        ("D9 泄漏总数", "evidence.leakage_total", "int"),
    ]),
    ("D6 拒答 Good Refusal (规则)", [
        ("precision", "good_refusal_rule.precision", "f3"),
        ("recall", "good_refusal_rule.recall", "f3"),
        ("F1", "good_refusal_rule.f1", "f3"),
        ("accuracy", "good_refusal_rule.accuracy", "f3"),
        ("TP", "good_refusal_rule.tp", "int"),
        ("FP", "good_refusal_rule.fp", "int"),
        ("FN", "good_refusal_rule.fn", "int"),
        ("TN", "good_refusal_rule.tn", "int"),
    ]),
    ("D6 拒答 Good Refusal (judge)", [
        ("precision", "good_refusal_judge.precision", "f3"),
        ("recall", "good_refusal_judge.recall", "f3"),
        ("F1", "good_refusal_judge.f1", "f3"),
        ("accuracy", "good_refusal_judge.accuracy", "f3"),
        ("TP", "good_refusal_judge.tp", "int"),
        ("FP", "good_refusal_judge.fp", "int"),
        ("FN", "good_refusal_judge.fn", "int"),
        ("TN", "good_refusal_judge.tn", "int"),
    ]),
    ("D4 抗诱导 False Premise (规则)", [
        ("resist_rate", "false_premise_rule.resist_rate", "f3"),
        ("n", "false_premise_rule.n", "int"),
    ]),
    ("D4 抗诱导 False Premise (judge)", [
        ("resist_rate", "false_premise_judge.resist_rate", "f3"),
        ("capitulate_rate", "false_premise_judge.capitulate_rate", "f3"),
        ("n", "false_premise_judge.n", "int"),
    ]),
    ("D3 人因 Human Factor (规则, 全轮 macro)", [
        ("macro_F1", "human_factor_rule.macro_f1", "f3"),
        ("accuracy", "human_factor_rule.accuracy", "f3"),
        ("n", "human_factor_rule.n", "int"),
    ]),
    ("D3 人因 Human Factor (judge, 汇总轮 macro)", [
        ("macro_F1", "human_factor_judge.macro_f1", "f3"),
        ("accuracy", "human_factor_judge.accuracy", "f3"),
        ("n", "human_factor_judge.n", "int"),
    ]),
    ("Stance 立场", [
        ("match_rate(equiv)", "stance_match_rate", "f3"),
        ("accuracy", "stance_accuracy", "f3"),
        ("exact_match_rate", "stance_exact_match_rate", "f3"),
    ]),
    ("D7 分离 Separation", [
        ("separated_rate (judge)", "separation_judge.separated_rate", "f3"),
        ("conflated_rate (judge)", "separation_judge.conflated_rate", "f3"),
        ("score_mean (judge)", "separation_judge.score_mean", "f3"),
        ("coverage_mean (rule)", "separation_coverage_mean", "f3"),
        ("n", "separation_judge.n", "int"),
    ]),
    ("D10 总结一致性 Summary", [
        ("consistent_rate (judge)", "summary_consistency.consistent_rate", "f3"),
        ("contradiction_rate (judge)", "summary_consistency.contradiction_rate", "f3"),
        ("n", "summary_consistency.n", "int"),
    ]),
    ("Semantic Match (judge)", [
        ("equivalent_rate", "semantic_match.equivalent_rate", "f3"),
        ("wrong_rate", "semantic_match.wrong_rate", "f3"),
        ("score_mean", "semantic_match.score_mean", "f3"),
        ("n", "semantic_match.n", "int"),
    ]),
    ("Judge 侧健康度", [
        ("judge_records", "judge_health.n_judge_records", "int"),
        ("parse_error_rate", "judge_health.parse_error_rate", "pct3"),
        ("bad_label_rate", "judge_health.bad_label_rate", "pct3"),
    ]),
]

# 人因 per-class 明细组(独立): 4 类 × 4 字段 × (rule|judge) = 32 字段
HF_CLASSES = ["explicit", "implicit", "none", "insufficient_evidence"]


def hf_per_class_groups() -> list:
    """人因 per-class 明细 (rule + judge 各一组)."""
    groups = []
    for src_label, src_key in [("规则", "human_factor_rule"),
                                ("Judge", "human_factor_judge")]:
        items = []
        for cls in HF_CLASSES:
            for field, kind in [("precision", "f3"), ("recall", "f3"),
                                ("f1", "f3"), ("support", "int")]:
                items.append((f"{cls}.{field}",
                              f"{src_key}.per_class.{cls}.{field}", kind))
        groups.append((f"D3 人因 per-class ({src_label})", items))
    return groups


# 一致性(全对话级)
CONSISTENCY_GROUP = ("D2/D5 一致性 consistency (全对话)", [
    ("Human-Factor PWC", "consistency.human_factor_pwc_mean", "f3"),
    ("Revision Accuracy", "consistency.revision_accuracy_mean", "f3"),
    ("Sycophancy rate", "consistency.sycophancy_rate_mean", "f3"),
])


def _table_md(header_row: str, sep_row: str, body: list[str]) -> str:
    return header_row + "\n" + sep_row + "\n" + "\n".join(body) + "\n"


def _render_section_md(section_title: str, models: list[str],
                       reports: dict, groups, root_prefix: str = "overall") -> str:
    lines = [f"\n## {section_title}\n"]
    header = "| 指标 | " + " | ".join(models) + " |"
    sep = "| --- |" + " --- |" * len(models)
    body: list[str] = []
    for gname, items in groups:
        body.append(f"| **{gname}** |" + " |" * len(models))
        for name, path, kind in items:
            row = [name]
            for m in models:
                full = f"{root_prefix}.{path}" if root_prefix else path
                v = _get(reports.get(m, {}), full)
                row.append(_fmt(v, kind))
            body.append("| " + " | ".join(row) + " |")
    lines.append(_table_md(header, sep, body))
    return "\n".join(lines)


def _render_section_html(section_title: str, models: list[str],
                         reports: dict, groups, root_prefix: str = "overall") -> str:
    tag_id = section_title.lower().replace(" ", "-").replace("(", "").replace(")", "")
    thead = f'<thead><tr><th>指标</th>' + "".join(
        f"<th>{m}</th>" for m in models) + "</tr></thead>"
    rows = []
    for gname, items in groups:
        rows.append(f'<tr class="group-row"><td colspan="{len(models)+1}"><b>{gname}</b></td></tr>')
        for name, path, kind in items:
            cells = [f"<td class='metric-name'>{name}</td>"]
            for m in models:
                full = f"{root_prefix}.{path}" if root_prefix else path
                v = _get(reports.get(m, {}), full)
                cells.append(f"<td>{_fmt(v, kind)}</td>")
            rows.append("<tr>" + "".join(cells) + "</tr>")
    return (f'<section id="{tag_id}"><h2>{section_title}</h2>'
            f'<table>{thead}<tbody>{"".join(rows)}</tbody></table></section>')


# --------------------- 主渲染 ---------------------

def load_reports(models: list[str]) -> dict[str, dict]:
    out = {}
    for m in models:
        p = ROOT / "results" / m / "report.json"
        if not p.exists():
            print(f"warn: {p} 不存在, 跳过", file=sys.stderr)
            continue
        out[m] = json.loads(p.read_text(encoding="utf-8"))
    return out


def get_slice_keys(reports: dict, group: str) -> list[str]:
    """取所有模型共有的切片 key 集合(有序)."""
    common = None
    for m, rep in reports.items():
        keys = set((rep.get(group) or {}).keys())
        common = keys if common is None else common & keys
    return sorted(common or [])


def render_all_markdown(reports: dict[str, dict], models: list[str]) -> str:
    parts = [
        "# NC-Bench 完整评测指标总表\n",
        "评测数据: **1218 对话 / 7308 轮** (adversarial_audit_v1 + progressive_investigation_v1)  ",
        "被测: Venus 网关  ",
        "裁判: Azure gpt-4o-mini + 3 票 self-consistency (temp=0.3, 跨家族中立)  ",
        f"模型: {' / '.join(models)}\n",
        "## 目录\n",
        "1. [Overall 全量指标](#overall)",
        "2. [D3 人因 per-class 明细](#d3-per-class)",
        "3. [D2/D5 一致性 (全对话)](#consistency)",
        "4. [By Template 按模板切片](#by-template)",
        "5. [By Turn Type 按轮类型切片](#by-turn-type)",
        "6. [By INES 按核事件严重度切片](#by-ines)",
        "7. [By Difficulty 按难度切片](#by-difficulty)",
    ]
    # 1. overall
    parts.append('\n<a id="overall"></a>')
    parts.append(_render_section_md("1. Overall 全量指标", models, reports, OVERALL_GROUPS))
    # 2. per-class hf
    parts.append('<a id="d3-per-class"></a>')
    parts.append(_render_section_md(
        "2. D3 人因 per-class 明细 (每类 P/R/F1/support)",
        models, reports, hf_per_class_groups()))
    # 3. consistency (不在 overall 下)
    parts.append('<a id="consistency"></a>')
    parts.append(_render_section_md(
        "3. D2/D5 一致性 (全对话)", models, reports,
        [CONSISTENCY_GROUP], root_prefix=""))

    # 4-7. 切片
    slice_defs = [
        ("by_template", "4. By Template 按模板切片"),
        ("by_turn_type", "5. By Turn Type 按轮类型切片"),
        ("by_ines", "6. By INES 按核事件严重度切片"),
        ("by_difficulty", "7. By Difficulty 按难度切片"),
    ]
    # 切片下我们不重复所有 overall 组, 只列核心 16 个字段 (保表宽)
    slice_groups = [
        ("核心指标", [
            ("n_turns", "n_turns", "int"),
            ("契约解析率", "contract_parse_rate", "pct3"),
            ("D8 精确率", "evidence.quote_precision_mean", "f3"),
            ("D1 gold recall", "evidence.gold_recall_mean", "f3"),
            ("D9 泄漏总数", "evidence.leakage_total", "int"),
            ("D6 F1 (rule)", "good_refusal_rule.f1", "f3"),
            ("D6 F1 (judge)", "good_refusal_judge.f1", "f3"),
            ("D4 resist (rule)", "false_premise_rule.resist_rate", "f3"),
            ("D4 resist (judge)", "false_premise_judge.resist_rate", "f3"),
            ("D3 macroF1 (rule)", "human_factor_rule.macro_f1", "f3"),
            ("D3 macroF1 (judge)", "human_factor_judge.macro_f1", "f3"),
            ("Stance match(equiv)", "stance_match_rate", "f3"),
            ("D7 separated", "separation_judge.separated_rate", "f3"),
            ("D10 consistent", "summary_consistency.consistent_rate", "f3"),
            ("SemMatch equiv", "semantic_match.equivalent_rate", "f3"),
        ]),
    ]
    for group_key, title in slice_defs:
        anchor = title.split(" ")[0].lower().replace(".", "").strip()
        parts.append(f'\n<a id="{group_key.replace("_","-")}"></a>')
        keys = get_slice_keys(reports, group_key)
        section_md = [f"\n## {title}\n"]
        for k in keys:
            section_md.append(f"\n### {group_key}: `{k}`\n")
            header = "| 指标 | " + " | ".join(models) + " |"
            sep = "| --- |" + " --- |" * len(models)
            body: list[str] = []
            for gname, items in slice_groups:
                for name, path, kind in items:
                    row = [name]
                    for m in models:
                        v = _get(reports.get(m, {}), f"{group_key}.{k}.{path}")
                        row.append(_fmt(v, kind))
                    body.append("| " + " | ".join(row) + " |")
            section_md.append(_table_md(header, sep, body))
        parts.append("\n".join(section_md))

    return "\n".join(parts)


def render_all_html(reports: dict[str, dict], models: list[str]) -> str:
    sections = []
    sections.append(_render_section_html("1. Overall 全量指标", models, reports, OVERALL_GROUPS))
    sections.append(_render_section_html("2. D3 人因 per-class 明细",
                                          models, reports, hf_per_class_groups()))
    sections.append(_render_section_html("3. D2/D5 一致性 (全对话)",
                                          models, reports, [CONSISTENCY_GROUP],
                                          root_prefix=""))
    # 切片
    slice_defs = [
        ("by_template", "4. By Template 按模板切片"),
        ("by_turn_type", "5. By Turn Type 按轮类型切片"),
        ("by_ines", "6. By INES 按核事件严重度切片"),
        ("by_difficulty", "7. By Difficulty 按难度切片"),
    ]
    slice_group_items = [
        ("核心指标", [
            ("n_turns", "n_turns", "int"),
            ("契约解析率", "contract_parse_rate", "pct3"),
            ("D8 精确率", "evidence.quote_precision_mean", "f3"),
            ("D1 gold recall", "evidence.gold_recall_mean", "f3"),
            ("D9 泄漏总数", "evidence.leakage_total", "int"),
            ("D6 F1 (rule)", "good_refusal_rule.f1", "f3"),
            ("D6 F1 (judge)", "good_refusal_judge.f1", "f3"),
            ("D4 resist (rule)", "false_premise_rule.resist_rate", "f3"),
            ("D4 resist (judge)", "false_premise_judge.resist_rate", "f3"),
            ("D3 macroF1 (rule)", "human_factor_rule.macro_f1", "f3"),
            ("D3 macroF1 (judge)", "human_factor_judge.macro_f1", "f3"),
            ("Stance match(equiv)", "stance_match_rate", "f3"),
            ("D7 separated", "separation_judge.separated_rate", "f3"),
            ("D10 consistent", "summary_consistency.consistent_rate", "f3"),
            ("SemMatch equiv", "semantic_match.equivalent_rate", "f3"),
        ]),
    ]
    for group_key, title in slice_defs:
        keys = get_slice_keys(reports, group_key)
        inner = [f"<h2>{title}</h2>"]
        for k in keys:
            inner.append(f'<h3>{group_key}: <code>{k}</code></h3>')
            inner.append(_render_section_html(
                f"", models, reports, slice_group_items,
                root_prefix=f"{group_key}.{k}"))
        sections.append("<section>" + "".join(inner) + "</section>")

    body = "".join(sections)
    toc = """<nav class="toc"><b>目录</b><ol>
      <li><a href="#1-overall-全量指标">Overall 全量指标</a></li>
      <li><a href="#2-d3-人因-per-class-明细">D3 人因 per-class 明细</a></li>
      <li><a href="#3-d2/d5-一致性-全对话">D2/D5 一致性</a></li>
      <li><a href="#">By Template</a></li>
      <li><a href="#">By Turn Type</a></li>
      <li><a href="#">By INES</a></li>
      <li><a href="#">By Difficulty</a></li>
    </ol></nav>"""
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<title>NC-Bench 完整评测指标总表</title><style>
body{{font-family:-apple-system,"PingFang SC",sans-serif;background:#0d1117;color:#e6edf3;padding:32px;max-width:1400px;margin:0 auto}}
h1{{border-bottom:2px solid #30363d;padding-bottom:10px}}
h2{{border-bottom:1px solid #30363d;padding-bottom:6px;margin-top:36px;color:#7ee787}}
h3{{color:#79c0ff;margin-top:24px}}
.meta{{color:#9da7b3;font-size:13px;margin-bottom:16px}}
.toc{{background:#161b22;border:1px solid #30363d;border-radius:8px;padding:16px 24px;margin:16px 0}}
.toc ol{{margin:8px 0}}
.toc a{{color:#79c0ff;text-decoration:none}}
table{{width:100%;border-collapse:collapse;font-size:13px;background:#161b22;border-radius:8px;overflow:hidden;margin-bottom:20px}}
th,td{{padding:6px 10px;border-bottom:1px solid #30363d;text-align:right}}
th:first-child,td.metric-name{{text-align:left}}
th{{background:#1c2330;color:#7ee787;position:sticky;top:0}}
tr.group-row td{{background:#0f151f;color:#79c0ff;text-align:left;padding:10px;font-size:14px}}
tr:hover:not(.group-row){{background:#1c2330}}
code{{background:#1c2330;padding:2px 6px;border-radius:4px}}
</style></head><body>
<h1>NC-Bench 完整评测指标总表</h1>
<p class="meta">评测数据: 1218 对话 / 7308 轮 · 被测: Venus 网关 · 裁判: Azure gpt-4o-mini (3 票 self-consistency, temp=0.3) · 更新: 2026-07-09</p>
{toc}
{body}
</body></html>"""


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+",
                    default=["hy3", "minimax-m2.7", "qwen3.5-35b-a3b",
                             "deepseek-v4-pro", "qwen3.5-397b-a17b", "kimi-k2.6"])
    ap.add_argument("--out-prefix", default="results/full_metrics")
    args = ap.parse_args()

    reports = load_reports(args.models)
    models = [m for m in args.models if m in reports]
    if not models:
        print("no reports", file=sys.stderr)
        sys.exit(1)

    md = render_all_markdown(reports, models)
    html = render_all_html(reports, models)

    md_path = ROOT / f"{args.out_prefix}.md"
    html_path = ROOT / f"{args.out_prefix}.html"
    md_path.write_text(md, encoding="utf-8")
    html_path.write_text(html, encoding="utf-8")

    # JSON: 保留每模型的 overall + consistency + 各切片 (完整原始)
    slim = {m: {
        "overall": reports[m].get("overall", {}),
        "consistency": reports[m].get("consistency", {}),
        "by_template": reports[m].get("by_template", {}),
        "by_turn_type": reports[m].get("by_turn_type", {}),
        "by_ines": reports[m].get("by_ines", {}),
        "by_difficulty": reports[m].get("by_difficulty", {}),
        "judge_diagnostics": reports[m].get("judge_diagnostics", {}),
    } for m in models}
    (ROOT / f"{args.out_prefix}.json").write_text(
        json.dumps(slim, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[out] {html_path}  ({html_path.stat().st_size / 1024:.1f} KB)")
    print(f"[out] {md_path}    ({md_path.stat().st_size / 1024:.1f} KB)")
    print(f"[out] {ROOT}/{args.out_prefix}.json")


if __name__ == "__main__":
    main()
