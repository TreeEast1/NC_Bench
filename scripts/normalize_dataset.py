#!/usr/bin/env python3
"""数据规范化：v1 -> v2（不破坏 v1）。

做三件事：
  1. 顶层补元数据 ines_rating / event_date / location（从 initial_context 抽取）。
  2. 去字段冗余：turn 层与 gold_response 层重复的 false_premise / should_revise，
     统一以 gold_response 内为权威，删除 turn 顶层副本。
  3. 标注 new_context 语义：增加顶层 new_context_semantics 字段（incremental/snapshot）。

输出: data/processed/laka_dialogbench_1218.v2.jsonl
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/processed/laka_dialogbench_1218.jsonl"
DST = ROOT / "data/processed/laka_dialogbench_1218.v2.jsonl"

_INES = re.compile(r"INES rating:\s*([^\n]+)", re.I)
_DATE = re.compile(r"Event date:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", re.I)
_LOC = re.compile(r"Location:\s*([^\n]+)", re.I)


def _clean_ines(raw: str | None) -> str | None:
    if not raw:
        return None
    m = re.search(r"INES\s*([0-9])", raw, re.I)
    return f"INES {m.group(1)}" if m else raw.strip()


def normalize_one(d: dict) -> dict:
    ctx = d.get("initial_context", "")
    ines = _INES.search(ctx)
    date = _DATE.search(ctx)
    loc = _LOC.search(ctx)
    d["ines_rating"] = d.get("ines_rating") or _clean_ines(ines.group(1) if ines else None)
    d["event_date"] = d.get("event_date") or (date.group(1).strip() if date else None)
    d["location"] = d.get("location") or (loc.group(1).strip() if loc else None)

    # new_context 语义：相邻轮高度重叠 => snapshot，否则 incremental
    seen = ""
    semantics = "none"
    for t in d.get("turns", []):
        nc = t.get("new_context", "")
        if nc:
            overlap = nc in seen if seen else False
            semantics = "snapshot" if overlap else "incremental"
            seen += "\n" + nc
        # 去冗余：删除 turn 顶层副本（保留 gold_response 内）
        for f in ("false_premise", "should_revise", "affected_fields", "prior_turn_reference"):
            if f in t and f in t.get("gold_response", {}):
                t.pop(f, None)
    d["new_context_semantics"] = semantics
    return d


def main() -> None:
    if not SRC.exists():
        print(f"[error] 源文件不存在: {SRC}", file=sys.stderr)
        sys.exit(1)
    n = 0
    with open(SRC, encoding="utf-8") as fin, open(DST, "w", encoding="utf-8") as fout:
        for line in fin:
            line = line.strip()
            if not line:
                continue
            d = normalize_one(json.loads(line))
            fout.write(json.dumps(d, ensure_ascii=False) + "\n")
            n += 1
    print(f"[done] 规范化 {n} 条 -> {DST}")
    # 简单核验
    with open(DST, encoding="utf-8") as f:
        first = json.loads(f.readline())
    print(f"  示例顶层元数据: ines={first.get('ines_rating')} "
          f"date={first.get('event_date')} loc={first.get('location')} "
          f"new_ctx={first.get('new_context_semantics')}")


if __name__ == "__main__":
    main()
