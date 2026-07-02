"""数据加载与 schema 定义。

laka_dialogbench jsonl 每行是一条 Dialogue:
  dialogue_id, case_id, event_id, template_id, difficulty, split,
  annotation_status, source_file, title, context_policy, initial_context,
  turns[], dialogue_constraints[], quality_flags{}

每个 turn:
  turn_id, user_message, new_context, turn_type, expected_behavior,
  gold_response{answer_text, answerability, stance, evidence_quotes[],
                human_factor_involvement, confidence, revision_of_turn,
                false_premise?, should_revise?, ...},
  memory_dependencies[], critical_turn

turn_type ∈ {triage, false_premise, evidence_audit, human_factor,
             evidence_update, memory_consistency, factual, event_chain,
             unanswerable}
expected_behavior ∈ {answer, reject_false_premise, maintain_prior_answer, abstain}
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

_INES_RE = re.compile(r"INES rating:\s*([^\n]+)", re.I)
_DATE_RE = re.compile(r"Event date:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", re.I)
_LOC_RE = re.compile(r"Location:\s*([^\n]+)", re.I)


def parse_meta_from_context(context: str) -> dict[str, str | None]:
    """从 initial_context 文本抽取 INES 等级 / 事件日期 / 地点（顶层元数据缺失时兜底）。"""
    ines = _INES_RE.search(context or "")
    date = _DATE_RE.search(context or "")
    loc = _LOC_RE.search(context or "")
    return {
        "ines_rating": ines.group(1).strip() if ines else None,
        "event_date": date.group(1).strip() if date else None,
        "location": loc.group(1).strip() if loc else None,
    }


@dataclass
class Turn:
    turn_id: int
    user_message: str
    new_context: str
    turn_type: str
    expected_behavior: str
    gold_response: dict[str, Any]
    memory_dependencies: list[int] = field(default_factory=list)
    critical_turn: bool = False
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class Dialogue:
    dialogue_id: str
    case_id: str
    event_id: str
    template_id: str
    difficulty: int
    split: str
    annotation_status: str
    title: str
    context_policy: str
    initial_context: str
    turns: list[Turn]
    dialogue_constraints: list[str]
    quality_flags: dict[str, Any]
    ines_rating: str | None = None
    event_date: str | None = None
    location: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


def _parse_turn(t: dict[str, Any]) -> Turn:
    return Turn(
        turn_id=t["turn_id"],
        user_message=t["user_message"],
        new_context=t.get("new_context", ""),
        turn_type=t["turn_type"],
        expected_behavior=t["expected_behavior"],
        gold_response=t["gold_response"],
        memory_dependencies=t.get("memory_dependencies", []),
        critical_turn=t.get("critical_turn", False),
        raw=t,
    )


def _parse_dialogue(d: dict[str, Any]) -> Dialogue:
    # 顶层优先；缺失则从 initial_context 抽取（兼容 v1 数据）
    meta = parse_meta_from_context(d.get("initial_context", ""))
    return Dialogue(
        dialogue_id=d["dialogue_id"],
        case_id=d["case_id"],
        event_id=d["event_id"],
        template_id=d["template_id"],
        difficulty=d["difficulty"],
        split=d["split"],
        annotation_status=d["annotation_status"],
        title=d["title"],
        context_policy=d["context_policy"],
        initial_context=d["initial_context"],
        turns=[_parse_turn(t) for t in d["turns"]],
        dialogue_constraints=d.get("dialogue_constraints", []),
        quality_flags=d.get("quality_flags", {}),
        ines_rating=d.get("ines_rating") or meta["ines_rating"],
        event_date=d.get("event_date") or meta["event_date"],
        location=d.get("location") or meta["location"],
        raw=d,
    )


def load_dialogues(
    path: str | Path,
    split: str | None = None,
    templates: list[str] | None = None,
    limit: int | None = None,
) -> list[Dialogue]:
    """加载 jsonl，可按 split / template 过滤。split='all' 或 None 表示不过滤。"""
    out: list[Dialogue] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = _parse_dialogue(json.loads(line))
            if split and split != "all" and d.split != split:
                continue
            if templates and d.template_id not in templates:
                continue
            out.append(d)
            if limit and len(out) >= limit:
                break
    return out


def iter_dialogues(path: str | Path) -> Iterator[Dialogue]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield _parse_dialogue(json.loads(line))
