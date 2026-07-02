"""Judge 可信度校准：judge 输出 vs 人工标注的一致率与 Cohen's κ。

输入两个等长的标签序列（judge_labels, human_labels），输出：
  - agreement（朴素一致率）
  - cohen_kappa（去除偶然一致）
用于报告"judge 可信度上界"，是冲 CCF-A 的关键证据。
"""
from __future__ import annotations

from collections import Counter


def agreement(a: list[str], b: list[str]) -> float:
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if not pairs:
        return float("nan")
    return sum(1 for x, y in pairs if x == y) / len(pairs)


def cohen_kappa(a: list[str], b: list[str]) -> float:
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    n = len(pairs)
    if n == 0:
        return float("nan")
    po = sum(1 for x, y in pairs if x == y) / n
    ca = Counter(x for x, _ in pairs)
    cb = Counter(y for _, y in pairs)
    labels = set(ca) | set(cb)
    pe = sum((ca[l] / n) * (cb[l] / n) for l in labels)
    if pe == 1.0:
        return 1.0
    return (po - pe) / (1 - pe)


def calibrate(judge_labels: list[str], human_labels: list[str]) -> dict:
    return {
        "n": len([1 for x, y in zip(judge_labels, human_labels)
                  if x is not None and y is not None]),
        "agreement": agreement(judge_labels, human_labels),
        "cohen_kappa": cohen_kappa(judge_labels, human_labels),
    }
