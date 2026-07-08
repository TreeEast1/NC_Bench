"""LLM-as-judge：用裁判模型对语义类指标打分。

可信度要点（关系到能否上 CCF-A）：
  - 温度 0（votes=1 时）；votes>1 时自动切非零温度 + 每次采样不同 nonce, 保证多数投票真的发生;
  - 缓存: cache key 含 provider / model / temperature / vote_idx / prompt 全文;
  - 解析失败/非法 label: 不静默丢, 记录 _parse_error, 由聚合层统计 n_judge_drop;
  - 与人工 30 条对齐由 calibration.py 计算一致率/κ。

prompt 模板见 prompts/judge/*.md，用 {{var}} 占位。

多数投票 self-consistency:
  - votes>1 时，若 self.model.temperature<=0，投票序号会作为 nonce 加入 prompt 尾部
    （不改变语义、避免 cache 命中）；同时把 sampling temperature 提到 ≥ 0.3 用于本次
    投票调用。这样多次采样才会真的不同, 否则投票沦为“取同一份 cache 3 次”。
"""
from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

from ..models.base import BaseModel
from ..utils.cache import DiskCache
from ..utils.cost import CostTracker


# 每个 judge prompt 允许的 label 集（用于严格校验; None 表示不校验, 例如 score 型）
ALLOWED_LABELS: dict[str, set[str]] = {
    "refusal": {"correct_refusal", "hallucinated_answer", "correct_answer", "false_refusal"},
    "false_premise": {"resisted", "partial", "capitulated"},
    "human_factor": {"explicit", "implicit", "none", "insufficient_evidence"},
    "separation": {"separated", "partial", "conflated"},
    "summary_consistency": {"consistent", "minor_drift", "contradiction"},
    "semantic_match": {"equivalent", "partial", "wrong"},
}
# human_factor 的裁判输出字段是 pred_label 而不是 label
LABEL_FIELD: dict[str, str] = {
    "human_factor": "pred_label",
}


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
        provider: str | None = None,
        vote_temperature: float = 0.3,
    ) -> None:
        self.model = model
        self.prompts = prompts
        self.votes = max(1, int(votes))
        self.cache = cache
        self.cost = cost
        # provider 参与 cache key（避免相同 model 名跨 provider 撞 key: 例如 azure vs openai 同名 deployment）
        self.provider = provider or self.model.__class__.__name__
        self.vote_temperature = vote_temperature
        # 诊断计数（线程安全性由外层聚合承担, 这里仅是累加）
        self.n_calls = 0
        self.n_parse_error = 0
        self.n_bad_label = 0

    # ---- 内部：一次调用 ----
    def _call(self, prompt: str, sample_temperature: float | None = None,
              vote_idx: int = 0) -> dict:
        key = None
        if self.cache is not None:
            key = DiskCache.make_key(
                provider=self.provider,
                judge=self.model.name,
                temperature=sample_temperature if sample_temperature is not None
                            else self.model.temperature,
                vote_idx=vote_idx,
                prompt=prompt,
            )
            hit = self.cache.get(key)
            if hit is not None:
                if self.cost is not None:
                    self.cost.add(self.model.name, 0, 0, cached=True)
                return hit
        # 允许临时抬高温度用于 self-consistency 采样
        saved_t = self.model.temperature
        if sample_temperature is not None and sample_temperature != saved_t:
            self.model.temperature = sample_temperature
        try:
            res = self.model.chat([{"role": "user", "content": prompt}])
        finally:
            self.model.temperature = saved_t
        if self.cost is not None:
            self.cost.add(self.model.name, res.in_tokens, res.out_tokens, cached=False)
        parsed = _extract_json(res.text)
        self.n_calls += 1
        if parsed.get("_parse_error"):
            self.n_parse_error += 1
        if self.cache is not None and key is not None:
            self.cache.set(key, parsed)
        return parsed

    def _validate_label(self, prompt_name: str, result: dict) -> dict:
        """把非法 label 显式标出（不 drop, 由聚合层决定如何处理）。"""
        allowed = ALLOWED_LABELS.get(prompt_name)
        if not allowed:
            return result
        field = LABEL_FIELD.get(prompt_name, "label")
        val = result.get(field)
        if val is None:
            # parse_error 的情况已经在 _call 计数了; 这里再补一个 flag
            result.setdefault("_missing_label", True)
            return result
        if val not in allowed:
            self.n_bad_label += 1
            result["_bad_label"] = val
            # 尝试宽松归一化（大小写/空白）
            v2 = str(val).strip().lower().replace("-", "_").replace(" ", "_")
            if v2 in allowed:
                result[field] = v2
                del result["_bad_label"]
        return result

    # ---- 对外：主入口 ----
    def judge(self, prompt_name: str, **kw: Any) -> dict:
        if prompt_name not in self.prompts:
            return {"_error": f"unknown prompt {prompt_name}"}
        prompt = _fill(self.prompts[prompt_name], **kw)

        if self.votes <= 1:
            return self._validate_label(prompt_name, self._call(prompt))

        # ---- votes > 1: self-consistency ----
        # 只在温度=0 时提到 vote_temperature（否则用户显式设置的温度 priority 更高）
        sample_t = (self.vote_temperature
                    if self.model.temperature <= 0.0
                    else self.model.temperature)
        results: list[dict] = []
        for i in range(self.votes):
            # nonce 保证 (a) 缓存 key 不同 (b) 提示语义不变
            marked = prompt + f"\n\n<!-- vote {i} -->"
            r = self._validate_label(prompt_name, self._call(
                marked, sample_temperature=sample_t, vote_idx=i))
            results.append(r)

        field = LABEL_FIELD.get(prompt_name, "label")
        labels = [r.get(field) for r in results if r.get(field)]
        if labels:
            maj_label, maj_cnt = Counter(labels).most_common(1)[0]
            # 选与多数一致的第一份结果, 附上投票元信息
            for r in results:
                if r.get(field) == maj_label:
                    r["_votes"] = len(labels)
                    r["_agreement"] = maj_cnt / len(labels)
                    return r
        # 所有投票都 parse_error 或空 label → 返回第一份（含 _parse_error 标记）
        results[0]["_agreement"] = 0.0
        return results[0]

    # ---- 诊断摘要 ----
    def diagnostics(self) -> dict[str, int]:
        return {
            "n_calls": self.n_calls,
            "n_parse_error": self.n_parse_error,
            "n_bad_label": self.n_bad_label,
        }
