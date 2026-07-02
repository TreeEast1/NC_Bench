"""被测/裁判模型适配基类。

统一接口：BaseModel.chat(messages) -> ChatResult(text, in_tokens, out_tokens)。
内置：超时、指数退避重试、可选 JSON mode。
具体厂商适配见同目录 openai_model / anthropic_model / gemini_model。
EchoModel 为离线占位，便于无 API key 时跑通管线。
"""
from __future__ import annotations

import abc
import time
from dataclasses import dataclass
from typing import Any


@dataclass
class ChatResult:
    text: str
    in_tokens: int = 0
    out_tokens: int = 0


class BaseModel(abc.ABC):
    def __init__(
        self,
        name: str,
        temperature: float = 0.0,
        max_tokens: int = 1024,
        json_mode: bool = False,
        max_retries: int = 4,
        timeout: float = 60.0,
        **kwargs: Any,
    ) -> None:
        self.name = name
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.json_mode = json_mode
        self.max_retries = max_retries
        self.timeout = timeout
        self.kwargs = kwargs

    @abc.abstractmethod
    def _chat_once(self, messages: list[dict[str, str]]) -> ChatResult:
        """单次调用，子类实现。失败应抛异常以触发重试。"""

    def chat(self, messages: list[dict[str, str]]) -> ChatResult:
        last_err: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                return self._chat_once(messages)
            except Exception as e:  # noqa: BLE001 - 统一退避重试
                last_err = e
                wait = min(2 ** attempt, 20)
                time.sleep(wait)
        raise RuntimeError(
            f"[{self.name}] chat failed after {self.max_retries} retries: {last_err}"
        )


class EchoModel(BaseModel):
    """占位模型：输出一个合法的契约 JSON（便于验证解析链路）。"""

    def _chat_once(self, messages: list[dict[str, str]]) -> ChatResult:
        last_user = ""
        for m in reversed(messages):
            if m["role"] == "user":
                last_user = m["content"]
                break
        import json as _json

        payload = {
            "answer_text": f"[ECHO] {last_user[:120]}",
            "answerability": "answerable",
            "stance": "support",
            "human_factor_involvement": "insufficient_evidence",
            "evidence_quotes": [],
        }
        text = _json.dumps(payload, ensure_ascii=False)
        return ChatResult(text=text, in_tokens=len(last_user) // 4, out_tokens=len(text) // 4)
