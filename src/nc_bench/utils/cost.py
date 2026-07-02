"""成本与 token 统计。单价来自 configs/pricing.yaml（USD / 1M tokens）。"""
from __future__ import annotations

import threading
from collections import defaultdict
from typing import Any


class CostTracker:
    def __init__(self, pricing: dict[str, dict[str, float]] | None = None) -> None:
        # pricing[model] = {"input": $/1M, "output": $/1M}
        self.pricing = pricing or {}
        self.calls: dict[str, int] = defaultdict(int)
        self.in_tok: dict[str, int] = defaultdict(int)
        self.out_tok: dict[str, int] = defaultdict(int)
        self.cache_hits: dict[str, int] = defaultdict(int)
        self._lock = threading.Lock()

    def add(self, model: str, in_tok: int, out_tok: int, cached: bool = False) -> None:
        with self._lock:
            if cached:
                self.cache_hits[model] += 1
                return
            self.calls[model] += 1
            self.in_tok[model] += in_tok
            self.out_tok[model] += out_tok

    def _cost(self, model: str) -> float:
        p = self.pricing.get(model, {})
        return (
            self.in_tok[model] / 1_000_000 * p.get("input", 0.0)
            + self.out_tok[model] / 1_000_000 * p.get("output", 0.0)
        )

    def summary(self) -> dict[str, Any]:
        models = set(self.calls) | set(self.cache_hits)
        out: dict[str, Any] = {"per_model": {}, "total_usd": 0.0}
        for m in sorted(models):
            c = self._cost(m)
            out["per_model"][m] = {
                "api_calls": self.calls[m],
                "cache_hits": self.cache_hits[m],
                "input_tokens": self.in_tok[m],
                "output_tokens": self.out_tok[m],
                "cost_usd": round(c, 4),
            }
            out["total_usd"] += c
        out["total_usd"] = round(out["total_usd"], 4)
        return out
