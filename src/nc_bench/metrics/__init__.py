"""规则/确定性指标层（基于结构化契约字段，CPU 秒级）。

每个模块提供 score_turn(...)，输入一个 TurnRun（或其字段），输出 dict。
语义类（D2/D7/D10 与 D3/D4 复核）由 judge 层处理，不在此。
"""
from . import (
    consistency,
    evidence_exactness,
    false_premise,
    human_factor,
    refusal,
    separation,
    stance,
)

__all__ = [
    "evidence_exactness",
    "refusal",
    "false_premise",
    "human_factor",
    "stance",
    "consistency",
    "separation",
]
