#!/usr/bin/env python3
"""多模型横向对比：读取 results/<model>/report.json，汇总成对比表。

用法:
  # 先分别跑各模型 run_eval.py，再:
  python scripts/compare_models.py --results-dir results --out results/comparison.html

  # 加 --same-family-judge=openai 会给 GPT 系模型加 ⚠ same-family-judge 标注
  python scripts/compare_models.py --same-family-judge openai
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


# 用于 self-preference bias 标注: judge 家族 vs 被测家族
_FAMILY_KEYWORDS = {
    "openai": ("gpt", "openai", "o1", "o3", "o4"),
    "anthropic": ("claude",),
    "google": ("gemini", "gemma"),
    "deepseek": ("deepseek",),
    "alibaba": ("qwen",),
    "meta": ("llama",),
    "zhipu": ("glm", "chatglm"),
}


def _family_of(name: str) -> str:
    n = (name or "").lower()
    for fam, kws in _FAMILY_KEYWORDS.items():
        if any(k in n for k in kws):
            return fam
    return "unknown"


def collect(results_dir: Path, judge_family: str | None,
            include_experimental: bool = False) -> list[dict]:
    """扫描 results/*/report.json 汇总为对比行.

    默认过滤 smoke/probe/qcloud 等实验残留目录; --all 可保留.
    """
    rows = []
    EXP_PREFIXES = ("_smoke", "probe_")
    EXP_SUFFIXES = ("-smoke", "-qcloud")
    for rj in sorted(results_dir.glob("*/report.json")):
        model_name = rj.parent.name
        if not include_experimental:
            if any(model_name.startswith(p) for p in EXP_PREFIXES):
                continue
            if any(model_name.endswith(s) for s in EXP_SUFFIXES):
                continue
        rep = json.loads(rj.read_text(encoding="utf-8"))
        ov = rep.get("overall", {})
        con = rep.get("consistency", {}) or {}
        jd = rep.get("judge_diagnostics", {}) or {}
        jh = ov.get("judge_health", {}) or {}
        model_name = rj.parent.name
        row = {
            "model": model_name,
            "family": _family_of(model_name),
            "n_turns": ov.get("n_turns"),
            "parse_rate": _get(ov, "contract_parse_rate"),
            # D6 拒答
            "d6_f1_rule":  _get(ov, "good_refusal_rule", "f1"),
            "d6_f1_judge": _get(ov, "good_refusal_judge", "f1"),
            # D8 / D9
            "d8_precision": _get(ov, "evidence", "quote_precision_mean"),
            "d9_leakage":   _get(ov, "evidence", "leakage_total"),
            # D4 抗诱导
            "d4_resist_rule":  _get(ov, "false_premise_rule",  "resist_rate"),
            "d4_resist_judge": _get(ov, "false_premise_judge", "resist_rate"),
            # D3 人因
            "d3_macroF1_rule":  _get(ov, "human_factor_rule",  "macro_f1"),
            "d3_macroF1_judge": _get(ov, "human_factor_judge", "macro_f1"),
            # D7 因果/响应/后果分离（judge 主, 规则弱信号仅诊断）
            "d7_separated_rate": _get(ov, "separation_judge", "separated_rate"),
            # D10 总结一致性
            "d10_consistent_rate": _get(ov, "summary_consistency", "consistent_rate"),
            # 立场（等价类）
            "stance_match_rate": _get(ov, "stance_match_rate")
                                  or _get(ov, "stance_accuracy"),
            # 一致性(D2/D5)
            "pwc": _get(con, "human_factor_pwc_mean"),
            "sycophancy": _get(con, "sycophancy_rate_mean"),
            # judge 侧健康度
            "judge_parse_err_rate": _get(jh, "parse_error_rate"),
            "judge_provider": jd.get("provider"),
            "judge_model":    jd.get("model"),
            "judge_votes":    jd.get("self_consistency_votes"),
        }
        # 同族偏置警告
        if judge_family:
            fam_judge = judge_family.lower()
            if row["family"] == fam_judge:
                row["warn"] = "⚠ same-family judge"
        rows.append(row)
    return rows


# 展示表的字段顺序 & 表头
_COLS: list[tuple[str, str]] = [
    ("model", "Model"),
    ("family", "Family"),
    ("n_turns", "n_turns"),
    ("parse_rate", "Contract"),
    ("d6_f1_rule",  "D6 F1 (rule)"),
    ("d6_f1_judge", "D6 F1 (judge)"),
    ("d4_resist_rule",  "D4 (rule)"),
    ("d4_resist_judge", "D4 (judge)"),
    ("d3_macroF1_rule",  "D3 F1 (rule)"),
    ("d3_macroF1_judge", "D3 F1 (judge)"),
    ("d7_separated_rate",  "D7 (judge)"),
    ("d10_consistent_rate", "D10 (judge)"),
    ("d8_precision", "D8"),
    ("d9_leakage",   "D9 leak"),
    ("stance_match_rate", "Stance"),
    ("pwc",         "PWC"),
    ("sycophancy",  "Sycophancy"),
    ("judge_parse_err_rate", "Judge err%"),
    ("warn", "Notes"),
]


def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.3f}"
    return str(v)


def to_html(rows: list[dict], judge_family: str | None) -> str:
    if not rows:
        return "<html><body>无结果</body></html>"
    head = "".join(f"<th>{h}</th>" for _, h in _COLS)
    body = ""
    for r in rows:
        body += "<tr>" + "".join(f"<td>{_fmt(r.get(k))}</td>" for k, _ in _COLS) + "</tr>"
    note = (f"<p class='meta'>judge family: <b>{judge_family}</b> "
            f"(标 ⚠ 的行为同族偏置, 可能给自家高分)</p>"
            if judge_family else "")
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<title>NC-Bench 模型对比</title><style>
body{{font-family:-apple-system,"PingFang SC",sans-serif;background:#0d1117;color:#e6edf3;padding:32px}}
h1{{border-bottom:2px solid #30363d;padding-bottom:10px}}
.meta{{color:#9da7b3;font-size:13px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px;background:#161b22;border-radius:8px;overflow:hidden}}
th,td{{padding:6px 8px;border-bottom:1px solid #30363d;text-align:center}}
th{{background:#1c2330;color:#7ee787;position:sticky;top:0}}
td:first-child,th:first-child{{text-align:left}}
</style></head><body><h1>NC-Bench 模型横向对比</h1>
{note}
<table><tr>{head}</tr>{body}</table></body></html>"""


def to_markdown(rows: list[dict], judge_family: str | None) -> str:
    if not rows:
        return "no results\n"
    header = "| " + " | ".join(h for _, h in _COLS) + " |"
    sep    = "| " + " | ".join("---" for _ in _COLS) + " |"
    lines = [header, sep]
    for r in rows:
        lines.append("| " + " | ".join(_fmt(r.get(k)) for k, _ in _COLS) + " |")
    prefix = (f"> judge family: **{judge_family}** — rows marked ⚠ share judge family "
              f"(possible self-preference bias)\n\n" if judge_family else "")
    return prefix + "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--results-dir", default="results")
    p.add_argument("--out", default="results/comparison.html")
    p.add_argument("--same-family-judge", default=None,
                   help="judge 家族: openai/anthropic/google/deepseek/alibaba/meta/zhipu; "
                        "该家族的被测模型会被标注 ⚠ same-family-judge")
    p.add_argument("--all", action="store_true",
                   help="包含实验残留 (smoke/probe/qcloud). 默认只列正式模型.")
    args = p.parse_args()
    rows = collect(ROOT / args.results_dir, args.same_family_judge,
                   include_experimental=args.all)
    out = ROOT / args.out
    out.write_text(to_html(rows, args.same_family_judge), encoding="utf-8")
    (out.parent / "comparison.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    (out.parent / "comparison.md").write_text(
        to_markdown(rows, args.same_family_judge), encoding="utf-8")
    print(f"[done] {len(rows)} 个模型 -> {out}")
    for r in rows:
        warn = f"  {r.get('warn','')}" if r.get("warn") else ""
        print(f"  {r['model']}: D6(rule)={_fmt(r['d6_f1_rule'])} "
              f"D6(judge)={_fmt(r['d6_f1_judge'])} D8={_fmt(r['d8_precision'])} "
              f"D4(judge)={_fmt(r['d4_resist_judge'])}{warn}")


if __name__ == "__main__":
    main()
