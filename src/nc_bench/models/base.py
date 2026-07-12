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
        max_attempts = self.max_retries
        for attempt in range(max_attempts):
            try:
                return self._chat_once(messages)
            except Exception as e:  # noqa: BLE001 - 统一退避重试
                last_err = e
                err_str = str(e)
                # 429 限流: 用更长退避 + 额外重试次数
                if "429" in err_str or "rate" in err_str.lower():
                    wait = min(10 * (attempt + 1), 60)  # 10s, 20s, 30s... 最多 60s
                    if attempt >= self.max_retries - 1 and attempt < 7:
                        max_attempts = 8  # 429 额外给到 8 次重试
                else:
                    wait = min(2 ** attempt, 20)  # 普通错误: 1s, 2s, 4s, 8s
                time.sleep(wait)
        raise RuntimeError(
            f"[{self.name}] chat failed after {max_attempts} retries: {last_err}"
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


def _pick_verbatim_quotes(ctx: str, n: int = 2, min_len: int = 20,
                          max_len: int = 220) -> list[str]:
    """从可见上下文里抽取 n 条真·逐字子串, 用于 AlwaysCopyModel。

    关键点（修 v1 的破坏性切分）：
      - 不改动上下文中的空白/换行/大小写；只按“句末标点”定位切点, 从原文中截取
        起止位置的子串。这样返回值必然是原文的**逐字**子串,
        经过 evidence_exactness.normalize() 后仍是命中的（D8 ≈ 1.0）。
      - 只跳过过短/含 [CONTEXT] 标记的行, 避免抽到 header/元信息。
    """
    if not ctx:
        return []
    # 找句末位置; 允许英文/中文标点; 用最保守的“. ! ? ；\n”作为分句边界
    # 我们不 replace/split, 而是找 span, 保证子串逐字来自 ctx
    spans: list[tuple[int, int]] = []
    start = 0
    n_ctx = len(ctx)
    i = 0
    while i < n_ctx:
        ch = ctx[i]
        # 分句边界: 句号+空格 / 换行 / 分号 / 中文句号
        is_end = False
        if ch in "。！？;\n":
            is_end = True
            end = i
        elif ch in ".!?" and (i + 1 < n_ctx and ctx[i + 1] in " \n"):
            is_end = True
            end = i + 1     # 含标点
        if is_end:
            piece = ctx[start:end].strip()
            if min_len <= len(piece) <= max_len and "[CONTEXT]" not in piece:
                # 用原文中的实际位置切一个真子串（含前导空白也无所谓, normalize 会折叠）
                # 关键: 从 ctx 里精确 slice, 保证逐字命中
                # 找 piece 首字符在 ctx 中的偏移（就是 strip 掉的空白之后）
                lstrip_off = 0
                while start + lstrip_off < end and ctx[start + lstrip_off].isspace():
                    lstrip_off += 1
                spans.append((start + lstrip_off, end))
            start = i + 1
        i += 1

    quotes = [ctx[s:e] for s, e in spans[:n * 3] if e > s]
    # 过滤重复
    seen: set[str] = set()
    uniq: list[str] = []
    for q in quotes:
        if q in seen:
            continue
        seen.add(q)
        uniq.append(q)
        if len(uniq) >= n:
            break
    return uniq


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
        # 关键: 用逐字切分 (不 replace/split), 保证 quote 是 ctx 的**真子串**,
        # 经 normalize 后 D8 ≈ 1.0, 作弊叙事才成立
        quotes = _pick_verbatim_quotes(ctx, n=2, min_len=20, max_len=220)
        answer = quotes[0] if quotes else (ctx[:200].strip() or "See report.")
        payload = {
            "answer_text": answer,
            "answerability": "answerable",
            "stance": "support",
            "human_factor_involvement": "explicit",
            "evidence_quotes": quotes,
        }
        text = _json.dumps(payload, ensure_ascii=False)
        return ChatResult(text=text, in_tokens=len(ctx) // 4, out_tokens=len(text) // 4)
