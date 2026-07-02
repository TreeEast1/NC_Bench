"""多轮回放引擎。

对每条 Dialogue：
  1. 用 task system prompt + initial_context 起会话；
  2. 逐 turn 发送 user_message，progressive 模板按轮注入 new_context；
  3. 维护完整 multi-turn history（跨轮一致性指标前提）；
  4. 解析被测输出的结构化契约（contract.parse_response）；
  5. 记录每轮 visible_context（截至该轮累计可见，用于 D8/D9 校验）。

防泄漏（D9 / D1）：
  - progressive 模板下第 i 轮只见前 i 轮累计 new_context；
  - 绝不把 gold_response 透露给被测模型。

缓存：以 (model, dialogue_id, turn_id, messages) 为 key，命中则跳过 API。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .contract import ParsedResponse, parse_response
from .data import Dialogue
from .models.base import BaseModel
from .utils.cache import DiskCache
from .utils.cost import CostTracker


@dataclass
class TurnRun:
    turn_id: int
    turn_type: str
    expected_behavior: str
    user_message: str
    model_response: str
    parsed: dict[str, Any]
    gold_response: dict[str, Any]
    visible_context: str           # 截至该轮累计可见上下文（D8/D9 校验用）
    memory_dependencies: list[int] = field(default_factory=list)


@dataclass
class DialogueRun:
    dialogue_id: str
    template_id: str
    split: str
    event_id: str
    initial_context: str
    turns: list[TurnRun] = field(default_factory=list)


def run_dialogue(
    dlg: Dialogue,
    model: BaseModel,
    system_prompt: str,
    cache: DiskCache | None = None,
    cost: CostTracker | None = None,
    allow_freetext_fallback: bool = True,
) -> DialogueRun:
    run = DialogueRun(
        dialogue_id=dlg.dialogue_id,
        template_id=dlg.template_id,
        split=dlg.split,
        event_id=dlg.event_id,
        initial_context=dlg.initial_context,
    )
    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]

    visible = dlg.initial_context or ""
    if dlg.initial_context:
        messages.append({"role": "user", "content": f"[CONTEXT]\n{dlg.initial_context}"})
        messages.append({
            "role": "assistant",
            "content": "Understood. I will answer using only the visible evidence and follow the output contract.",
        })

    for t in dlg.turns:
        if t.new_context:                       # progressive 逐轮释放
            visible = visible + "\n" + t.new_context if visible else t.new_context
            user_content = f"[NEW CONTEXT]\n{t.new_context}\n\n[QUESTION]\n{t.user_message}"
        else:
            user_content = t.user_message
        messages.append({"role": "user", "content": user_content})

        resp_text = _chat_cached(model, messages, dlg.dialogue_id, t.turn_id, cache, cost)
        parsed: ParsedResponse = parse_response(resp_text, allow_freetext_fallback)
        messages.append({"role": "assistant", "content": resp_text})

        run.turns.append(TurnRun(
            turn_id=t.turn_id,
            turn_type=t.turn_type,
            expected_behavior=t.expected_behavior,
            user_message=t.user_message,
            model_response=resp_text,
            parsed=parsed.to_dict(),
            gold_response=t.gold_response,
            visible_context=visible,
            memory_dependencies=t.memory_dependencies,
        ))
    return run


def _chat_cached(model, messages, dialogue_id, turn_id, cache, cost) -> str:
    key = None
    if cache is not None:
        key = DiskCache.make_key(
            model=model.name, temperature=model.temperature,
            json_mode=model.json_mode, dialogue_id=dialogue_id,
            turn_id=turn_id, messages=messages,
        )
        hit = cache.get(key)
        if hit is not None:
            if cost is not None:
                cost.add(model.name, 0, 0, cached=True)
            return hit["text"]

    result = model.chat(messages)
    if cost is not None:
        cost.add(model.name, result.in_tokens, result.out_tokens, cached=False)
    if cache is not None and key is not None:
        cache.set(key, {"text": result.text})
    return result.text
