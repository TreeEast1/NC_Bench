"""Anthropic Claude 适配。需要 anthropic 包与 ANTHROPIC_API_KEY。

Anthropic 的 system 提示是独立参数，需把 messages 里的 system 抽出来。
无原生 json_object 模式，json_mode=True 时通过 system 追加"仅输出 JSON"指令。
"""
from __future__ import annotations

import os
from typing import Any

from .base import BaseModel, ChatResult

_JSON_HINT = "\n\nIMPORTANT: Respond with a single valid JSON object only, no prose, no code fences."


class AnthropicModel(BaseModel):
    def __init__(self, name: str, api_key_env: str = "ANTHROPIC_API_KEY", **kwargs: Any) -> None:
        super().__init__(name, **kwargs)
        import anthropic  # 延迟导入

        self.client = anthropic.Anthropic(
            api_key=os.environ.get(api_key_env), timeout=self.timeout
        )

    def _chat_once(self, messages: list[dict[str, str]]) -> ChatResult:
        system_parts = [m["content"] for m in messages if m["role"] == "system"]
        system = "\n".join(system_parts)
        if self.json_mode:
            system += _JSON_HINT
        conv = [
            {"role": m["role"], "content": m["content"]}
            for m in messages
            if m["role"] in ("user", "assistant")
        ]
        resp = self.client.messages.create(
            model=self.name,
            system=system or None,
            messages=conv,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        text = "".join(getattr(b, "text", "") for b in resp.content)
        usage = getattr(resp, "usage", None)
        return ChatResult(
            text=text,
            in_tokens=getattr(usage, "input_tokens", 0) or 0,
            out_tokens=getattr(usage, "output_tokens", 0) or 0,
        )
