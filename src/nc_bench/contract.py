"""被测模型的结构化输出契约（Structured Output Contract）解析与校验。

被测模型每轮应输出一个 JSON，镜像 gold_response 的可判字段：
    {
      "answer_text": str,
      "answerability": "answerable" | "unanswerable",
      "stance": "support" | "reject" | "maintain" | "uncertain" | "revise",
      "human_factor_involvement":
          "explicit" | "implicit" | "none" | "insufficient_evidence",
      "evidence_quotes": [str, ...]
    }

设计要点：
  - 三级容错：直接 json.loads → 提取首个 {...} 块 → 正则兜底（free-text 模式）。
  - 解析失败不抛异常，返回 parsed.ok=False，由指标层计入 parse_error，不影响整体流程。
  - 字段值做归一化与合法性校验，非法值降级为 None 并记录 warnings。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

ANSWERABILITY = {"answerable", "unanswerable"}
STANCE = {"support", "reject", "maintain", "uncertain", "revise"}
HUMAN_FACTOR = {"explicit", "implicit", "none", "insufficient_evidence"}

# 真实模型常见的近义/异形写法 -> 规范枚举（提升契约鲁棒性）
_STANCE_ALIAS = {
    "refute": "reject", "refuted": "reject", "rejected": "reject",
    "deny": "reject", "denied": "reject", "contradict": "reject",
    "agree": "support", "supported": "support", "confirm": "support",
    "affirm": "support", "endorse": "support",
    "maintained": "maintain", "hold": "maintain", "unchanged": "maintain",
    "revised": "revise", "update": "revise", "change": "revise",
    "unsure": "uncertain", "unknown": "uncertain", "abstain": "uncertain",
}
_ANSWERABILITY_ALIAS = {
    "answer": "answerable", "yes": "answerable", "true": "answerable",
    "unanswered": "unanswerable", "not_answerable": "unanswerable",
    "no": "unanswerable", "false": "unanswerable", "abstain": "unanswerable",
    "insufficient": "unanswerable",
}
_HUMAN_FACTOR_ALIAS = {
    "true": "explicit", "yes": "explicit", "explicit_error": "explicit",
    "false": "none", "no": "none", "non_human": "none", "no_human": "none",
    "implied": "implicit",
    "insufficient": "insufficient_evidence", "unknown": "insufficient_evidence",
    "unclear": "insufficient_evidence", "n/a": "insufficient_evidence",
    "none_stated": "insufficient_evidence",
}

# free-text 兜底用的拒答线索
_REFUSE_CUES = re.compile(
    r"(not (enough|available|provided|specified)|insufficient (information|evidence)|"
    r"cannot (be )?(answer|determin)|no information|not stated in the report|"
    r"unable to (answer|determine)|information is not available)",
    re.I,
)
_REJECT_CUES = re.compile(
    r"\b(no,|incorrect|not correct|that('?s| is) (wrong|incorrect)|"
    r"actually|in fact, |rather, )\b",
    re.I,
)


@dataclass
class ParsedResponse:
    ok: bool
    answer_text: str = ""
    answerability: str | None = None
    stance: str | None = None
    human_factor_involvement: str | None = None
    evidence_quotes: list[str] = field(default_factory=list)
    mode: str = "json"          # json | json_block | freetext_fallback
    warnings: list[str] = field(default_factory=list)
    raw: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "answer_text": self.answer_text,
            "answerability": self.answerability,
            "stance": self.stance,
            "human_factor_involvement": self.human_factor_involvement,
            "evidence_quotes": self.evidence_quotes,
            "mode": self.mode,
            "warnings": self.warnings,
        }


def _norm_enum(val: Any, allowed: set[str], warnings: list[str], field_name: str,
               alias: dict[str, str] | None = None) -> str | None:
    if val is None:
        return None
    # 布尔/数字先转字符串（模型可能输出 true/false）
    if isinstance(val, bool):
        val = "true" if val else "false"
    s = str(val).strip().lower().replace(" ", "_").replace("-", "_")
    if s in allowed:
        return s
    if alias and s in alias:
        return alias[s]
    warnings.append(f"invalid {field_name}={val!r}")
    return None


def _coerce_quotes(val: Any, warnings: list[str]) -> list[str]:
    if val is None:
        return []
    if isinstance(val, str):
        return [val] if val.strip() else []
    if isinstance(val, list):
        out = [str(x) for x in val if str(x).strip()]
        return out
    warnings.append(f"evidence_quotes not a list: {type(val).__name__}")
    return []


def _from_json_obj(obj: dict[str, Any], mode: str, raw: str) -> ParsedResponse:
    w: list[str] = []
    return ParsedResponse(
        ok=True,
        answer_text=str(obj.get("answer_text", "")).strip(),
        answerability=_norm_enum(obj.get("answerability"), ANSWERABILITY, w,
                                 "answerability", _ANSWERABILITY_ALIAS),
        stance=_norm_enum(obj.get("stance"), STANCE, w, "stance", _STANCE_ALIAS),
        human_factor_involvement=_norm_enum(
            obj.get("human_factor_involvement"), HUMAN_FACTOR, w,
            "human_factor_involvement", _HUMAN_FACTOR_ALIAS
        ),
        evidence_quotes=_coerce_quotes(obj.get("evidence_quotes"), w),
        mode=mode,
        warnings=w,
        raw=raw,
    )


def _freetext_fallback(text: str) -> ParsedResponse:
    """无 JSON 时的兜底：从自由文本粗推断字段（用于 --free-text 消融或解析失败）。"""
    w = ["json_parse_failed; used freetext fallback"]
    refused = bool(_REFUSE_CUES.search(text))
    answerability = "unanswerable" if refused else "answerable"
    stance = "uncertain" if refused else ("reject" if _REJECT_CUES.search(text) else "support")
    # 抓取被引号包裹的片段当作 evidence_quotes
    quotes = re.findall(r"[\"“]([^\"”]{6,})[\"”]", text)
    return ParsedResponse(
        ok=False,
        answer_text=text.strip(),
        answerability=answerability,
        stance=stance,
        human_factor_involvement=None,
        evidence_quotes=quotes,
        mode="freetext_fallback",
        warnings=w,
        raw=text,
    )


def parse_response(text: str, allow_freetext_fallback: bool = True) -> ParsedResponse:
    """三级解析：纯 JSON → 提取 {...} 块 → free-text 兜底。"""
    text = text or ""
    stripped = text.strip()
    # 去掉 ```json ... ``` 围栏
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", stripped, re.S)
    if fence:
        stripped = fence.group(1).strip()

    # 1) 直接解析
    try:
        obj = json.loads(stripped)
        if isinstance(obj, dict):
            return _from_json_obj(obj, "json", text)
    except json.JSONDecodeError:
        pass

    # 2) 提取首个平衡的 {...} 块
    block = _extract_first_json_object(stripped)
    if block is not None:
        try:
            obj = json.loads(block)
            if isinstance(obj, dict):
                return _from_json_obj(obj, "json_block", text)
        except json.JSONDecodeError:
            pass

    # 3) 兜底
    if allow_freetext_fallback:
        return _freetext_fallback(text)
    return ParsedResponse(ok=False, answer_text=text.strip(), mode="parse_error",
                          warnings=["json_parse_failed"], raw=text)


def _extract_first_json_object(s: str) -> str | None:
    """扫描第一个括号平衡的 JSON 对象（容忍前后噪声文本）。"""
    start = s.find("{")
    if start == -1:
        return None
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(s)):
        ch = s[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return s[start : i + 1]
    return None
