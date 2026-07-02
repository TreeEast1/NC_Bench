"""LLM-as-judge：用裁判模型对语义类指标打分。

可信度要点（关系到能否上 CCF-A）：
  - 温度 0；
  - votes>1 时多次采样取多数（self-consistency）；
  - 缓存（同一 prompt 不重复计费）；
  - 解析失败容错（不崩溃，标记 _parse_error）；
  - 与人工 30 条对齐由 calibration.py 计算一致率/κ。

prompt 模板见 prompts/judge/*.md，用 {{var}} 占位。
"""
from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

from ..models.base import BaseModel
from ..utils.cache import DiskCache
from ..utils.cost import CostTracker


def _fill(template: str, **kw: Any) -> str:
    out = template
    for k, v in kw.items():
        out = out.replace("{{" + k + "}}", str(v))
    return out


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return {"_parse_error": True, "raw": text}
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return {"_parse_error": True, "raw": text}


class LLMJudge:
    def __init__(
        self,
        model: BaseModel,
        prompts: dict[str, str],
        votes: int = 1,
        cache: DiskCache | None = None,
        cost: CostTracker | None = None,
    ) -> None:
        self.model = model
        self.prompts = prompts
        self.votes = votes
        self.cache = cache
        self.cost = cost

    def _call(self, prompt: str) -> dict:
        key = None
        if self.cache is not None:
            key = DiskCache.make_key(
                judge=self.model.name, temperature=self.model.temperature, prompt=prompt
            )
            hit = self.cache.get(key)
            if hit is not None:
                if self.cost is not None:
                    self.cost.add(self.model.name, 0, 0, cached=True)
                return hit
        res = self.model.chat([{"role": "user", "content": prompt}])
        if self.cost is not None:
            self.cost.add(self.model.name, res.in_tokens, res.out_tokens, cached=False)
        parsed = _extract_json(res.text)
        if self.cache is not None and key is not None:
            self.cache.set(key, parsed)
        return parsed

    def judge(self, prompt_name: str, **kw: Any) -> dict:
        if prompt_name not in self.prompts:
            return {"_error": f"unknown prompt {prompt_name}"}
        prompt = _fill(self.prompts[prompt_name], **kw)
        if self.votes <= 1:
            return self._call(prompt)
        results = [self._call(prompt) for _ in range(self.votes)]
        labels = [r.get("label") for r in results if r.get("label")]
        if labels:
            maj = Counter(labels).most_common(1)[0][0]
            for r in results:
                if r.get("label") == maj:
                    r["_votes"] = len(labels)
                    r["_agreement"] = labels.count(maj) / len(labels)
                    return r
        return results[0]
