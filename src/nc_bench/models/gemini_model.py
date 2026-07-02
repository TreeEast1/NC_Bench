"""Google Gemini 适配。需要 google-generativeai 包与 GOOGLE_API_KEY。

将 OpenAI 风格 messages 转为 Gemini 的 contents（system 并入首条 user，
role 'assistant' 映射为 'model'）。json_mode=True 时设 response_mime_type。
"""
from __future__ import annotations

import os
from typing import Any

from .base import BaseModel, ChatResult


class GeminiModel(BaseModel):
    def __init__(self, name: str, api_key_env: str = "GOOGLE_API_KEY", **kwargs: Any) -> None:
        super().__init__(name, **kwargs)
        import google.generativeai as genai  # 延迟导入

        genai.configure(api_key=os.environ.get(api_key_env))
        self._genai = genai

    def _to_contents(self, messages: list[dict[str, str]]) -> tuple[str, list[dict[str, Any]]]:
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        contents: list[dict[str, Any]] = []
        for m in messages:
            if m["role"] == "system":
                continue
            role = "model" if m["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [m["content"]]})
        return system, contents

    def _chat_once(self, messages: list[dict[str, str]]) -> ChatResult:
        system, contents = self._to_contents(messages)
        gen_cfg: dict[str, Any] = {
            "temperature": self.temperature,
            "max_output_tokens": self.max_tokens,
        }
        if self.json_mode:
            gen_cfg["response_mime_type"] = "application/json"
        model = self._genai.GenerativeModel(
            model_name=self.name,
            system_instruction=system or None,
            generation_config=gen_cfg,
        )
        resp = model.generate_content(contents)
        text = getattr(resp, "text", "") or ""
        um = getattr(resp, "usage_metadata", None)
        return ChatResult(
            text=text,
            in_tokens=getattr(um, "prompt_token_count", 0) or 0,
            out_tokens=getattr(um, "candidates_token_count", 0) or 0,
        )
