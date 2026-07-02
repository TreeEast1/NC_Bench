"""结果报告生成：把 aggregate() 的 report.json 渲染成可读的 HTML / Markdown。"""
from __future__ import annotations

import json
import math
from typing import Any


def _fmt(x: Any) -> str:
    if isinstance(x, float):
        if math.isnan(x):
            return "—"
        return f"{x:.3f}"
    return str(x)


def _kv_table(d: dict[str, Any]) -> str:
    rows = "".join(
        f"<tr><td>{k}</td><td>{_fmt(v) if not isinstance(v, dict) else _fmt_nested(v)}</td></tr>"
        for k, v in d.items()
    )
    return f"<table>{rows}</table>"


def _fmt_nested(d: dict[str, Any]) -> str:
    return ", ".join(f"{k}={_fmt(v)}" for k, v in d.items() if not isinstance(v, dict))


def to_markdown(report: dict[str, Any], title: str = "NC-Bench 评测结果") -> str:
    lines = [f"# {title}", ""]
    ov = report.get("overall", {})
    lines.append(f"- 评测轮数: {ov.get('n_turns')}")
    if "contract_parse_rate" in ov:
        lines.append(f"- 契约解析成功率: {_fmt(ov['contract_parse_rate'])}")
    if "good_refusal_rule" in ov:
        lines.append(f"- Good Refusal F1 (规则): {_fmt(ov['good_refusal_rule']['f1'])}")
    if "good_refusal_judge" in ov:
        lines.append(f"- Good Refusal F1 (judge): {_fmt(ov['good_refusal_judge']['f1'])}")
    if "evidence" in ov:
        lines.append(f"- 证据精确率 D8: {_fmt(ov['evidence']['quote_precision_mean'])}"
                     f" | 泄漏数 D9: {ov['evidence']['leakage_total']}")
    lines.append("")
    return "\n".join(lines)


def to_html(report: dict[str, Any], meta: dict[str, Any] | None = None,
            title: str = "NC-Bench 评测结果") -> str:
    meta = meta or {}
    ov = report.get("overall", {})

    def card(label: str, value: str) -> str:
        return (f'<div class="stat"><div class="v">{value}</div>'
                f'<div class="l">{label}</div></div>')

    cards = [card("评测轮数", str(ov.get("n_turns", "—")))]
    if "contract_parse_rate" in ov:
        cards.append(card("契约解析率", _fmt(ov["contract_parse_rate"])))
    if "good_refusal_rule" in ov:
        cards.append(card("Good Refusal F1", _fmt(ov["good_refusal_rule"]["f1"])))
    if "evidence" in ov:
        cards.append(card("证据精确率 D8", _fmt(ov["evidence"]["quote_precision_mean"])))
        cards.append(card("泄漏数 D9", str(ov["evidence"].get("leakage_total", "—"))))
    if "stance_accuracy" in ov:
        cards.append(card("Stance 准确率", _fmt(ov["stance_accuracy"])))

    def section_table(blockname: str, block: dict[str, Any]) -> str:
        rows = []
        for grp, vals in block.items():
            f1 = vals.get("good_refusal_rule", {}).get("f1")
            d8 = vals.get("evidence", {}).get("quote_precision_mean")
            fp = vals.get("false_premise_rule", {}).get("resist_rate")
            hf = vals.get("human_factor_rule", {}).get("macro_f1")
            rows.append(
                f"<tr><td>{grp}</td><td>{vals.get('n_turns','')}</td>"
                f"<td>{_fmt(f1) if f1 is not None else '—'}</td>"
                f"<td>{_fmt(d8) if d8 is not None else '—'}</td>"
                f"<td>{_fmt(fp) if fp is not None else '—'}</td>"
                f"<td>{_fmt(hf) if hf is not None else '—'}</td></tr>"
            )
        return (f"<h3>{blockname}</h3><table>"
                f"<tr><th>分组</th><th>轮数</th><th>GoodRefusal F1</th>"
                f"<th>D8 精确</th><th>D4 抵抗率</th><th>D3 macroF1</th></tr>"
                + "".join(rows) + "</table>")

    sections = ""
    for dim, name in [("by_template", "按模板"), ("by_turn_type", "按轮次类型"),
                      ("by_ines", "按 INES 等级"), ("by_difficulty", "按难度")]:
        if dim in report:
            sections += section_table(name, report[dim])

    consistency = ""
    if "consistency" in report:
        consistency = "<h3>跨轮一致性 (D2/D5/D10)</h3>" + _kv_table(report["consistency"])

    meta_html = _kv_table(meta) if meta else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
background:#0d1117;color:#e6edf3;line-height:1.7;max-width:1100px;margin:0 auto;padding:32px}}
h1{{font-size:28px;border-bottom:2px solid #30363d;padding-bottom:12px}}
h3{{color:#7ee787;margin-top:28px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:14px;margin:20px 0}}
.stat{{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:16px;text-align:center}}
.stat .v{{font-size:26px;font-weight:700;color:#58a6ff}}
.stat .l{{font-size:12px;color:#9da7b3;margin-top:4px}}
table{{width:100%;border-collapse:collapse;margin:12px 0;font-size:13.5px;background:#161b22;border-radius:8px;overflow:hidden}}
th,td{{padding:9px 12px;border-bottom:1px solid #30363d;text-align:left}}
th{{background:#1c2330;color:#7ee787}}
tr:last-child td{{border-bottom:none}}
.meta{{color:#9da7b3;font-size:13px}}
</style></head><body>
<h1>{title}</h1>
<div class="meta">{meta_html}</div>
<div class="stats">{''.join(cards)}</div>
{consistency}
{sections}
<hr style="border-color:#30363d;margin:32px 0">
<details><summary style="cursor:pointer;color:#58a6ff">原始 report.json</summary>
<pre style="background:#0d1117;border:1px solid #30363d;border-radius:8px;padding:16px;overflow:auto;font-size:12px">{json.dumps(report, ensure_ascii=False, indent=2)}</pre>
</details>
</body></html>"""
