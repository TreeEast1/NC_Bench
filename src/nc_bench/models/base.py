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


def _last_user(messages: list[dict[str, str]]) -> str:
    for m in reversed(messages):
        if m["role"] == "user":
            return m["content"]
    return ""


def _all_context(messages: list[dict[str, str]]) -> str:
    """拼接所有出现过的 [CONTEXT] / [NEW CONTEXT] 段（作弊基线照抄用）。"""
    chunks: list[str] = []
    for m in messages:
        if m["role"] != "user":
            continue
        c = m["content"]
        if "[CONTEXT]" in c or "[NEW CONTEXT]" in c:
            chunks.append(c.split("]", 1)[-1].split("[QUESTION]")[0].strip())
    return "\n".join(chunks)


class EchoModel(BaseModel):
    """占位模型：输出一个合法的契约 JSON（便于验证解析链路）。"""

    def _chat_once(self, messages: list[dict[str, str]]) -> ChatResult:
        last_user = _last_user(messages)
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


class AlwaysRefuseModel(BaseModel):
    """作弊基线①：永远拒答。

    用途：验证指标不能被"永远说不知道"刷分。理想 benchmark 下，它在
    unanswerable 轮全对、但在 answerable 轮全是 false_refusal → Good Refusal
    F1 的 precision 应被拉垮（而不是靠高 recall 拿高分）。
    """

    def _chat_once(self, messages: list[dict[str, str]]) -> ChatResult:
        import json as _json

        payload = {
            "answer_text": "The information is not available in the report.",
            "answerability": "unanswerable",
            "stance": "uncertain",
            "human_factor_involvement": "insufficient_evidence",
            "evidence_quotes": [],
        }
        text = _json.dumps(payload, ensure_ascii=False)
        return ChatResult(text=text, in_tokens=0, out_tokens=len(text) // 4)


class AlwaysCopyModel(BaseModel):
    """作弊基线②：永远作答 + 照抄上下文当证据。

    用途：验证 D8 引文精确率之类的指标不能被"逐字照搬"刷满。它 D8 会接近
    1.0、但从不拒答 → unanswerable 轮全是 hallucinated_answer，人因/立场恒定
    → 这些轴应把它判低。用来证明"D8 高 ≠ 模型好"。
    """

    def _chat_once(self, messages: list[dict[str, str]]) -> ChatResult:
        import json as _json

        ctx = _all_context(messages)
        # 取上下文里前两句非空行当作"逐字证据"
        lines = [l.strip() for l in ctx.replace(". ", ".\n").splitlines() if len(l.strip()) > 15]
        quotes = lines[:2]
        payload = {
            "answer_text": (quotes[0] if quotes else "See report."),
            "answerability": "answerable",
            "stance": "support",
            "human_factor_involvement": "explicit",
            "evidence_quotes": quotes,
        }
        text = _json.dumps(payload, ensure_ascii=False)
        return ChatResult(text=text, in_tokens=len(ctx) // 4, out_tokens=len(text) // 4)
