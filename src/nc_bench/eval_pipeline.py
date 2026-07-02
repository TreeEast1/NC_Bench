"""评测主流程编排：run → 规则指标 → judge → 聚合。

被 scripts/run_eval.py 调用。把所有部件串起来，处理缓存/成本/分层标签。
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from .aggregate import aggregate
from .data import Dialogue
from .judge import LLMJudge, judge_dialogue
from .metrics import (
    consistency, evidence_exactness, false_premise, human_factor,
    refusal, separation, stance,
)
from .models.base import BaseModel
from .runner import DialogueRun, run_dialogue
from .utils.cache import DiskCache
from .utils.cost import CostTracker


def ines_bucket(ines_rating: str | None) -> str:
    if not ines_rating:
        return "unknown"
    m = ines_rating.strip().upper().replace("INES", "").strip()
    return f"INES_{m[0]}" if m and m[0].isdigit() else "unknown"


def _rule_metrics_for_turn(tr, dlg: Dialogue) -> dict[str, Any]:
    parsed = tr.parsed
    rec: dict[str, Any] = {
        "dialogue_id": tr_dialogue_id(tr, dlg),
        "template_id": dlg.template_id,
        "turn_id": tr.turn_id,
        "turn_type": tr.turn_type,
        "difficulty": dlg.difficulty,
        "ines_bucket": ines_bucket(dlg.ines_rating),
        "parse_ok": parsed.get("ok", False),
        "evidence": evidence_exactness.score_turn(parsed, tr.gold_response, tr.visible_context),
        "refusal": refusal.score_turn(parsed, tr.gold_response),
        "false_premise": false_premise.score_turn(parsed, tr.gold_response),
        "human_factor": human_factor.score_turn(parsed, tr.gold_response),
        "stance": stance.score_turn(parsed, tr.gold_response),
        "separation": separation.score_turn(parsed, tr.turn_type),
    }
    return rec


def tr_dialogue_id(tr, dlg: Dialogue) -> str:
    return dlg.dialogue_id


def _open_append(path):
    if path is None:
        return None
    from pathlib import Path
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    return open(p, "a", encoding="utf-8")


def _trace_turn(tr, dlg) -> dict:
    """单轮完整 trace（请求形态 + 原始响应 + 解析 + gold），用于细节审计。"""
    return {
        "dialogue_id": dlg.dialogue_id,
        "template_id": dlg.template_id,
        "event_id": dlg.event_id,
        "turn_id": tr.turn_id,
        "turn_type": tr.turn_type,
        "expected_behavior": tr.expected_behavior,
        "user_message": tr.user_message,
        "visible_context_len": len(tr.visible_context),
        "model_response_raw": tr.model_response,
        "parsed": tr.parsed,
        "gold_response": tr.gold_response,
    }


def _process_one(dlg, model, system_prompt, judge, cache, cost,
                 rules_only, allow_freetext_fallback):
    """处理单条对话，返回 (per_turn_list, per_dialogue, judge_list, trace_list)。线程内执行。"""
    run: DialogueRun = run_dialogue(
        dlg, model, system_prompt, cache=cache, cost=cost,
        allow_freetext_fallback=allow_freetext_fallback,
    )
    pt = [_rule_metrics_for_turn(tr, dlg) for tr in run.turns]
    trace = [_trace_turn(tr, dlg) for tr in run.turns]
    pd = consistency.score_dialogue(run.turns)
    jr = []
    if judge is not None and not rules_only:
        jr = judge_dialogue(run, judge)
    return pt, pd, jr, trace


def run_pipeline(
    dialogues: list[Dialogue],
    model: BaseModel,
    system_prompt: str,
    judge: LLMJudge | None = None,
    cache: DiskCache | None = None,
    cost: CostTracker | None = None,
    rules_only: bool = False,
    allow_freetext_fallback: bool = True,
    progress: bool = True,
    trace_path: str | None = None,
    per_turn_path: str | None = None,
    judge_path: str | None = None,
    done_dialogues: set | None = None,
    log_every: int = 5,
    concurrency: int = 1,                     # 并发对话数（线程池）
) -> dict[str, Any]:
    import json as _json
    import threading
    import time as _time
    from concurrent.futures import ThreadPoolExecutor, as_completed

    per_turn: list[dict] = []
    per_dialogue: list[dict] = []
    judge_records: list[dict] = []
    done_dialogues = done_dialogues or set()

    f_trace = _open_append(trace_path)
    f_pt = _open_append(per_turn_path)
    f_judge = _open_append(judge_path)
    write_lock = threading.Lock()
    t0 = _time.time()

    todo = [d for d in dialogues if d.dialogue_id not in done_dialogues]
    n_skip = len(dialogues) - len(todo)
    total = len(dialogues)

    def _persist(pt, pd, jr, trace):
        with write_lock:
            per_turn.extend(pt)
            per_dialogue.append(pd)
            judge_records.extend(jr)
            if f_pt:
                for r in pt:
                    f_pt.write(_json.dumps(r, ensure_ascii=False) + "\n")
            if f_trace:
                for r in trace:
                    f_trace.write(_json.dumps(r, ensure_ascii=False) + "\n")
            if f_judge:
                for j in jr:
                    f_judge.write(_json.dumps(j, ensure_ascii=False) + "\n")
            for fh in (f_pt, f_trace, f_judge):
                if fh:
                    fh.flush()

    def _log(done):
        el = _time.time() - t0
        rate = el / done if done else 0
        eta = rate * (len(todo) - done)
        cs = cost.summary() if cost else {}
        print(f"  [pipeline] {done}/{len(todo)} done (skip {n_skip}, total {total}) "
              f"| {el:.0f}s, ETA {eta:.0f}s | ${cs.get('total_usd', 0)}", flush=True)

    try:
        if concurrency <= 1:
            for k, dlg in enumerate(todo, 1):
                res = _process_one(dlg, model, system_prompt, judge, cache, cost,
                                   rules_only, allow_freetext_fallback)
                _persist(*res)
                if progress and (k % log_every == 0 or k == len(todo)):
                    _log(k)
        else:
            done = 0
            with ThreadPoolExecutor(max_workers=concurrency) as ex:
                futs = {ex.submit(_process_one, dlg, model, system_prompt, judge,
                                  cache, cost, rules_only, allow_freetext_fallback): dlg
                        for dlg in todo}
                for fut in as_completed(futs):
                    try:
                        res = fut.result()
                        _persist(*res)
                    except Exception as e:  # noqa: BLE001
                        print(f"  [error] {futs[fut].dialogue_id}: {e}", flush=True)
                    done += 1
                    if progress and (done % log_every == 0 or done == len(todo)):
                        _log(done)
    finally:
        for fh in (f_trace, f_pt, f_judge):
            if fh:
                fh.close()

    # 合并 judge 结果回 per_turn（按 dialogue_id+turn_id）
    if judge_records:
        jmap = {(j["dialogue_id"], j["turn_id"]): j for j in judge_records}
        for rec in per_turn:
            key = (rec["dialogue_id"], rec["turn_id"])
            if key in jmap:
                for k, v in jmap[key].items():
                    if k.endswith("_judge") or k in ("semantic_match", "summary_consistency"):
                        rec[k] = v

    report = aggregate(per_turn, per_dialogue)
    return {"report": report, "per_turn": per_turn,
            "per_dialogue": per_dialogue, "judge_records": judge_records}
