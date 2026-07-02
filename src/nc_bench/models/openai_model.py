"""OpenAI 及兼容端点（vLLM / DeepSeek / 智谱 GLM 等设置 base_url 即可）。

需要 openai>=1.30。通过环境变量 OPENAI_API_KEY / OPENAI_BASE_URL 或显式参数配置。
json_mode=True 时启用 response_format={"type":"json_object"}。
"""
from __future__ import annotations

import os
from typing import Any

from .base import BaseModel, ChatResult


class OpenAIModel(BaseModel):
    def __init__(self, name: str, base_url: str | None = None,
                 api_key_env: str = "OPENAI_API_KEY", **kwargs: Any) -> None:
        super().__init__(name, **kwargs)
        from openai import OpenAI  # 延迟导入

        key = os.environ.get(api_key_env) or os.environ.get("OPENAI_API_KEY")
        self.client = OpenAI(
            base_url=base_url or os.environ.get("OPENAI_BASE_URL"),
            api_key=key,
            timeout=self.timeout,
        )

    def _chat_once(self, messages: list[dict[str, str]]) -> ChatResult:
        kw: dict[str, Any] = dict(
            model=self.name,
            messages=messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        if self.json_mode:
            kw["response_format"] = {"type": "json_object"}
        resp = self.client.chat.completions.create(**kw)
        text = resp.choices[0].message.content or ""
        usage = getattr(resp, "usage", None)
        return ChatResult(
            text=text,
            in_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            out_tokens=getattr(usage, "completion_tokens", 0) or 0,
        )
