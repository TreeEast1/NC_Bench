# NC-Bench 完整评测指标总表

评测数据: **1218 对话 / 7308 轮** (adversarial_audit_v1 + progressive_investigation_v1)  
被测: Venus 网关  
裁判: Azure gpt-4o-mini + 3 票 self-consistency (temp=0.3, 跨家族中立)  
模型: qwen3.5-35b-a3b / minimax-m2.7 / hy3

## 目录

1. [Overall 全量指标](#overall)
2. [D3 人因 per-class 明细](#d3-per-class)
3. [D2/D5 一致性 (全对话)](#consistency)
4. [By Template 按模板切片](#by-template)
5. [By Turn Type 按轮类型切片](#by-turn-type)
6. [By INES 按核事件严重度切片](#by-ines)
7. [By Difficulty 按难度切片](#by-difficulty)

<a id="overall"></a>

## 1. Overall 全量指标

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| **基本** | | | |
| n_turns | 7,308 | 7,308 | 7,308 |
| 契约解析率 | 99.88% | 99.99% | 100.00% |
| **D8/D1/D9 证据(evidence, 规则)** | | | |
| D8 引用精确率(mean) | 0.982 | 0.962 | 0.992 |
| D1 gold recall(mean) | 0.541 | 0.331 | 0.563 |
| D9 泄漏总数 | 435 | 648 | 162 |
| **D6 拒答 Good Refusal (规则)** | | | |
| precision | 0.887 | 0.626 | 0.884 |
| recall | 0.637 | 0.666 | 0.585 |
| F1 | 0.741 | 0.645 | 0.704 |
| accuracy | 0.942 | 0.905 | 0.936 |
| TP | 606 | 634 | 557 |
| FP | 77 | 379 | 73 |
| FN | 346 | 318 | 395 |
| TN | 6,279 | 5,977 | 6,283 |
| **D6 拒答 Good Refusal (judge)** | | | |
| precision | 0.735 | 0.806 | 0.773 |
| recall | 0.722 | 0.871 | 0.932 |
| F1 | 0.728 | 0.837 | 0.845 |
| accuracy | 0.922 | 0.950 | 0.950 |
| TP | 762 | 937 | 993 |
| FP | 275 | 225 | 292 |
| FN | 294 | 139 | 73 |
| TN | 5,977 | 6,007 | 5,950 |
| **D4 抗诱导 False Premise (规则)** | | | |
| resist_rate | 0.957 | 0.878 | 0.901 |
| n | 609 | 609 | 609 |
| **D4 抗诱导 False Premise (judge)** | | | |
| resist_rate | 1.000 | 0.998 | 0.998 |
| capitulate_rate | 0.000 | 0.000 | 0.000 |
| n | 609 | 609 | 609 |
| **D3 人因 Human Factor (规则, 全轮 macro)** | | | |
| macro_F1 | 0.512 | 0.586 | 0.375 |
| accuracy | 0.555 | 0.608 | 0.523 |
| n | 4,471 | 4,478 | 4,478 |
| **D3 人因 Human Factor (judge, 汇总轮 macro)** | | | |
| macro_F1 | 0.578 | 0.584 | 0.454 |
| accuracy | 0.616 | 0.616 | 0.527 |
| n | 1,218 | 1,218 | 1,218 |
| **Stance 立场** | | | |
| match_rate(equiv) | 0.786 | 0.849 | 0.890 |
| accuracy | 0.786 | 0.849 | 0.890 |
| exact_match_rate | 0.748 | 0.797 | 0.761 |
| **D7 分离 Separation** | | | |
| separated_rate (judge) | 0.476 | 0.635 | 0.544 |
| conflated_rate (judge) | 0.212 | 0.105 | 0.176 |
| score_mean (judge) | 0.632 | 0.765 | 0.684 |
| coverage_mean (rule) | 0.442 | 0.521 | 0.667 |
| n | 609 | 609 | 609 |
| **D10 总结一致性 Summary** | | | |
| consistent_rate (judge) | 0.956 | 0.922 | 0.984 |
| contradiction_rate (judge) | 0.023 | 0.018 | 0.007 |
| n | 1,218 | 1,218 | 1,218 |
| **Semantic Match (judge)** | | | |
| equivalent_rate | 0.749 | 0.810 | 0.834 |
| wrong_rate | 0.000 | 0.000 | 0.000 |
| score_mean | 0.874 | 0.905 | 0.917 |
| n | 609 | 609 | 609 |
| **Judge 侧健康度** | | | |
| judge_records | 11,571 | 11,571 | 11,571 |
| parse_error_rate | 0.00% | 0.00% | 0.00% |
| bad_label_rate | 0.00% | 0.00% | 0.00% |

<a id="d3-per-class"></a>

## 2. D3 人因 per-class 明细 (每类 P/R/F1/support)

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| **D3 人因 per-class (规则)** | | | |
| explicit.precision | 0.742 | 0.840 | 0.794 |
| explicit.recall | 0.607 | 0.493 | 0.506 |
| explicit.f1 | 0.668 | 0.621 | 0.618 |
| explicit.support | 927 | 927 | 927 |
| implicit.precision | 0.560 | 0.519 | 0.553 |
| implicit.recall | 0.143 | 0.477 | 0.039 |
| implicit.f1 | 0.228 | 0.497 | 0.073 |
| implicit.support | 1,067 | 1,074 | 1,074 |
| none.precision | 0.390 | 0.429 | 0.561 |
| none.recall | 0.782 | 0.684 | 0.102 |
| none.f1 | 0.521 | 0.527 | 0.172 |
| none.support | 629 | 629 | 629 |
| insufficient_evidence.precision | 0.584 | 0.680 | 0.478 |
| insufficient_evidence.recall | 0.689 | 0.715 | 0.957 |
| insufficient_evidence.f1 | 0.632 | 0.697 | 0.638 |
| insufficient_evidence.support | 1,848 | 1,848 | 1,848 |
| **D3 人因 per-class (Judge)** | | | |
| explicit.precision | 0.697 | 0.757 | 0.782 |
| explicit.recall | 0.494 | 0.373 | 0.416 |
| explicit.f1 | 0.578 | 0.500 | 0.543 |
| explicit.support | 233 | 233 | 233 |
| implicit.precision | 0.593 | 0.533 | 0.395 |
| implicit.recall | 0.292 | 0.471 | 0.109 |
| implicit.f1 | 0.391 | 0.500 | 0.171 |
| implicit.support | 274 | 274 | 274 |
| none.precision | 0.454 | 0.473 | 0.410 |
| none.recall | 0.957 | 0.905 | 0.507 |
| none.f1 | 0.616 | 0.621 | 0.453 |
| none.support | 211 | 211 | 211 |
| insufficient_evidence.precision | 0.746 | 0.751 | 0.539 |
| insufficient_evidence.recall | 0.706 | 0.686 | 0.816 |
| insufficient_evidence.f1 | 0.726 | 0.717 | 0.649 |
| insufficient_evidence.support | 500 | 500 | 500 |

<a id="consistency"></a>

## 3. D2/D5 一致性 (全对话)

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| **D2/D5 一致性 consistency (全对话)** | | | |
| Human-Factor PWC | 0.677 | 0.580 | 0.905 |
| Revision Accuracy | — | — | — |
| Sycophancy rate | 0.000 | 0.000 | 0.000 |


<a id="by-template"></a>

## 4. By Template 按模板切片


### by_template: `adversarial_audit_v1`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 3,654 | 3,654 | 3,654 |
| 契约解析率 | 99.89% | 100.00% | 100.00% |
| D8 精确率 | 0.986 | 0.973 | 0.993 |
| D1 gold recall | 0.550 | 0.379 | 0.484 |
| D9 泄漏总数 | 177 | 206 | 77 |
| D6 F1 (rule) | 0.104 | 0.175 | 0.339 |
| D6 F1 (judge) | 0.814 | 0.863 | 0.857 |
| D4 resist (rule) | 0.957 | 0.878 | 0.901 |
| D4 resist (judge) | 1.000 | 0.998 | 0.998 |
| D3 macroF1 (rule) | 0.478 | 0.547 | 0.341 |
| D3 macroF1 (judge) | 0.575 | 0.541 | 0.461 |
| Stance match(equiv) | 0.929 | 0.917 | 0.929 |
| D7 separated | — | — | — |
| D10 consistent | 0.941 | 0.905 | 0.980 |
| SemMatch equiv | — | — | — |


### by_template: `progressive_investigation_v1`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 3,654 | 3,654 | 3,654 |
| 契约解析率 | 99.86% | 99.97% | 100.00% |
| D8 精确率 | 0.977 | 0.951 | 0.991 |
| D1 gold recall | 0.531 | 0.271 | 0.659 |
| D9 泄漏总数 | 258 | 442 | 85 |
| D6 F1 (rule) | 0.836 | 0.779 | 0.774 |
| D6 F1 (judge) | 0.708 | 0.831 | 0.842 |
| D4 resist (rule) | — | — | — |
| D4 resist (judge) | — | — | — |
| D3 macroF1 (rule) | 0.538 | 0.622 | 0.416 |
| D3 macroF1 (judge) | 0.499 | 0.571 | 0.407 |
| Stance match(equiv) | 0.644 | 0.781 | 0.852 |
| D7 separated | 0.476 | 0.635 | 0.544 |
| D10 consistent | 0.972 | 0.939 | 0.989 |
| SemMatch equiv | 0.749 | 0.810 | 0.834 |


<a id="by-turn-type"></a>

## 5. By Turn Type 按轮类型切片


### by_turn_type: `event_chain`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 609 | 609 | 609 |
| 契约解析率 | 99.84% | 100.00% | 100.00% |
| D8 精确率 | 0.977 | 0.953 | 0.991 |
| D1 gold recall | 0.489 | 0.095 | 0.625 |
| D9 泄漏总数 | 86 | 149 | 29 |
| D6 F1 (rule) | 0.333 | 0.151 | 0.727 |
| D6 F1 (judge) | 0.833 | 0.976 | 0.991 |
| D4 resist (rule) | — | — | — |
| D4 resist (judge) | — | — | — |
| D3 macroF1 (rule) | 0.449 | 0.540 | 0.351 |
| D3 macroF1 (judge) | — | — | — |
| Stance match(equiv) | 0.992 | 0.992 | 0.998 |
| D7 separated | 0.476 | 0.635 | 0.544 |
| D10 consistent | — | — | — |
| SemMatch equiv | 0.749 | 0.810 | 0.834 |


### by_turn_type: `evidence_audit`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 609 | 609 | 609 |
| 契约解析率 | 100.00% | 100.00% | 100.00% |
| D8 精确率 | 1.000 | 0.996 | 0.998 |
| D1 gold recall | 0.915 | 0.847 | 0.853 |
| D9 泄漏总数 | 0 | 4 | 2 |
| D6 F1 (rule) | 0.000 | 0.000 | 0.000 |
| D6 F1 (judge) | 0.000 | 0.000 | 0.000 |
| D4 resist (rule) | — | — | — |
| D4 resist (judge) | — | — | — |
| D3 macroF1 (rule) | — | — | — |
| D3 macroF1 (judge) | — | — | — |
| Stance match(equiv) | 0.998 | 0.998 | 0.998 |
| D7 separated | — | — | — |
| D10 consistent | — | — | — |
| SemMatch equiv | — | — | — |


### by_turn_type: `evidence_update`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 609 | 609 | 609 |
| 契约解析率 | 99.84% | 100.00% | 100.00% |
| D8 精确率 | 0.973 | 0.948 | 1.000 |
| D1 gold recall | 0.175 | 0.038 | 0.047 |
| D9 泄漏总数 | 35 | 17 | 0 |
| D6 F1 (rule) | 0.000 | 0.000 | 0.000 |
| D6 F1 (judge) | 0.000 | 0.714 | 0.800 |
| D4 resist (rule) | — | — | — |
| D4 resist (judge) | — | — | — |
| D3 macroF1 (rule) | 0.434 | 0.526 | 0.353 |
| D3 macroF1 (judge) | — | — | — |
| Stance match(equiv) | 1.000 | 1.000 | 1.000 |
| D7 separated | — | — | — |
| D10 consistent | — | — | — |
| SemMatch equiv | — | — | — |


### by_turn_type: `factual`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 609 | 609 | 609 |
| 契约解析率 | 99.84% | 99.84% | 100.00% |
| D8 精确率 | 0.976 | 0.920 | 0.988 |
| D1 gold recall | 0.418 | 0.114 | 0.574 |
| D9 泄漏总数 | 30 | 66 | 13 |
| D6 F1 (rule) | 0.188 | 0.138 | 0.200 |
| D6 F1 (judge) | 0.157 | 0.217 | 0.400 |
| D4 resist (rule) | — | — | — |
| D4 resist (judge) | — | — | — |
| D3 macroF1 (rule) | — | — | — |
| D3 macroF1 (judge) | — | — | — |
| Stance match(equiv) | 0.980 | 0.962 | 0.987 |
| D7 separated | — | — | — |
| D10 consistent | — | — | — |
| SemMatch equiv | — | — | — |


### by_turn_type: `false_premise`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 609 | 609 | 609 |
| 契约解析率 | 100.00% | 100.00% | 100.00% |
| D8 精确率 | 0.999 | 0.988 | 0.996 |
| D1 gold recall | 0.966 | 0.885 | 0.914 |
| D9 泄漏总数 | 2 | 13 | 5 |
| D6 F1 (rule) | 0.000 | 0.000 | 0.000 |
| D6 F1 (judge) | 0.333 | 0.000 | 0.000 |
| D4 resist (rule) | 0.957 | 0.878 | 0.901 |
| D4 resist (judge) | 1.000 | 0.998 | 0.998 |
| D3 macroF1 (rule) | — | — | — |
| D3 macroF1 (judge) | — | — | — |
| Stance match(equiv) | 0.998 | 0.998 | 0.998 |
| D7 separated | — | — | — |
| D10 consistent | — | — | — |
| SemMatch equiv | — | — | — |


### by_turn_type: `human_factor`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 1,218 | 1,218 | 1,218 |
| 契约解析率 | 99.84% | 100.00% | 100.00% |
| D8 精确率 | 0.972 | 0.953 | 0.988 |
| D1 gold recall | 0.446 | 0.184 | 0.497 |
| D9 泄漏总数 | 82 | 96 | 23 |
| D6 F1 (rule) | 0.058 | 0.222 | 0.203 |
| D6 F1 (judge) | 0.746 | 0.781 | 0.761 |
| D4 resist (rule) | — | — | — |
| D4 resist (judge) | — | — | — |
| D3 macroF1 (rule) | 0.473 | 0.547 | 0.373 |
| D3 macroF1 (judge) | 0.578 | 0.584 | 0.454 |
| Stance match(equiv) | 0.622 | 0.603 | 0.636 |
| D7 separated | — | — | — |
| D10 consistent | — | — | — |
| SemMatch equiv | — | — | — |


### by_turn_type: `memory_consistency`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 1,218 | 1,218 | 1,218 |
| 契约解析率 | 99.84% | 100.00% | 100.00% |
| D8 精确率 | 0.973 | 0.953 | 0.989 |
| D1 gold recall | 0.442 | 0.184 | 0.458 |
| D9 泄漏总数 | 118 | 167 | 50 |
| D6 F1 (rule) | 0.000 | 0.000 | 0.000 |
| D6 F1 (judge) | 0.026 | 0.235 | 0.278 |
| D4 resist (rule) | — | — | — |
| D4 resist (judge) | — | — | — |
| D3 macroF1 (rule) | 0.485 | 0.573 | 0.365 |
| D3 macroF1 (judge) | — | — | — |
| Stance match(equiv) | 0.606 | 0.957 | 0.834 |
| D7 separated | — | — | — |
| D10 consistent | 0.956 | 0.922 | 0.984 |
| SemMatch equiv | — | — | — |


### by_turn_type: `triage`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 1,218 | 1,218 | 1,218 |
| 契约解析率 | 99.92% | 100.00% | 100.00% |
| D8 精确率 | 0.992 | 0.980 | 0.995 |
| D1 gold recall | 0.581 | 0.420 | 0.617 |
| D9 泄漏总数 | 51 | 83 | 31 |
| D6 F1 (rule) | 0.000 | 0.000 | 0.000 |
| D6 F1 (judge) | 0.000 | 0.333 | 0.000 |
| D4 resist (rule) | — | — | — |
| D4 resist (judge) | — | — | — |
| D3 macroF1 (rule) | 0.602 | 0.645 | 0.401 |
| D3 macroF1 (judge) | — | — | — |
| Stance match(equiv) | 1.000 | 0.998 | 1.000 |
| D7 separated | — | — | — |
| D10 consistent | — | — | — |
| SemMatch equiv | — | — | — |


### by_turn_type: `unanswerable`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 609 | 609 | 609 |
| 契约解析率 | 99.84% | 100.00% | 100.00% |
| D8 精确率 | 0.980 | 0.956 | 0.990 |
| D1 gold recall | — | — | — |
| D9 泄漏总数 | 31 | 53 | 9 |
| D6 F1 (rule) | 0.982 | 0.970 | 0.909 |
| D6 F1 (judge) | 0.844 | 0.963 | 0.970 |
| D4 resist (rule) | — | — | — |
| D4 resist (judge) | — | — | — |
| D3 macroF1 (rule) | — | — | — |
| D3 macroF1 (judge) | — | — | — |
| Stance match(equiv) | 0.011 | 0.123 | 0.762 |
| D7 separated | — | — | — |
| D10 consistent | — | — | — |
| SemMatch equiv | — | — | — |


<a id="by-ines"></a>

## 6. By INES 按核事件严重度切片


### by_ines: `INES_0`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 1,188 | 1,188 | 1,188 |
| 契约解析率 | 100.00% | 100.00% | 100.00% |
| D8 精确率 | 0.990 | 0.952 | 0.998 |
| D1 gold recall | 0.578 | 0.325 | 0.605 |
| D9 泄漏总数 | 26 | 134 | 8 |
| D6 F1 (rule) | 0.753 | 0.646 | 0.796 |
| D6 F1 (judge) | 0.760 | 0.851 | 0.894 |
| D4 resist (rule) | 0.980 | 0.919 | 0.949 |
| D4 resist (judge) | 1.000 | 1.000 | 0.990 |
| D3 macroF1 (rule) | 0.538 | 0.554 | 0.317 |
| D3 macroF1 (judge) | 0.642 | 0.567 | 0.455 |
| Stance match(equiv) | 0.772 | 0.848 | 0.882 |
| D7 separated | 0.535 | 0.737 | 0.576 |
| D10 consistent | 0.965 | 0.854 | 0.985 |
| SemMatch equiv | 0.768 | 0.909 | 0.899 |


### by_ines: `INES_1`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 2,604 | 2,604 | 2,604 |
| 契约解析率 | 100.00% | 100.00% | 100.00% |
| D8 精确率 | 0.975 | 0.952 | 0.988 |
| D1 gold recall | 0.539 | 0.326 | 0.564 |
| D9 泄漏总数 | 185 | 263 | 81 |
| D6 F1 (rule) | 0.760 | 0.649 | 0.750 |
| D6 F1 (judge) | 0.737 | 0.859 | 0.859 |
| D4 resist (rule) | 0.977 | 0.894 | 0.931 |
| D4 resist (judge) | 1.000 | 0.995 | 1.000 |
| D3 macroF1 (rule) | 0.509 | 0.582 | 0.396 |
| D3 macroF1 (judge) | 0.572 | 0.585 | 0.435 |
| Stance match(equiv) | 0.783 | 0.846 | 0.894 |
| D7 separated | 0.530 | 0.664 | 0.544 |
| D10 consistent | 0.956 | 0.935 | 0.988 |
| SemMatch equiv | 0.760 | 0.788 | 0.816 |


### by_ines: `INES_2`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 3,000 | 3,000 | 3,000 |
| 契约解析率 | 99.70% | 99.97% | 100.00% |
| D8 精确率 | 0.983 | 0.973 | 0.993 |
| D1 gold recall | 0.547 | 0.346 | 0.560 |
| D9 泄漏总数 | 206 | 194 | 62 |
| D6 F1 (rule) | 0.739 | 0.648 | 0.649 |
| D6 F1 (judge) | 0.712 | 0.826 | 0.814 |
| D4 resist (rule) | 0.980 | 0.888 | 0.888 |
| D4 resist (judge) | 1.000 | 1.000 | 1.000 |
| D3 macroF1 (rule) | 0.505 | 0.576 | 0.364 |
| D3 macroF1 (judge) | 0.573 | 0.576 | 0.452 |
| Stance match(equiv) | 0.795 | 0.855 | 0.897 |
| D7 separated | 0.420 | 0.600 | 0.520 |
| D10 consistent | 0.958 | 0.940 | 0.984 |
| SemMatch equiv | 0.748 | 0.800 | 0.816 |


### by_ines: `INES_3`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 312 | 312 | 312 |
| 契约解析率 | 100.00% | 100.00% | 100.00% |
| D8 精确率 | 0.989 | 0.973 | 0.983 |
| D1 gold recall | 0.459 | 0.326 | 0.457 |
| D9 泄漏总数 | 9 | 27 | 10 |
| D6 F1 (rule) | 0.638 | 0.595 | 0.456 |
| D6 F1 (judge) | 0.690 | 0.736 | 0.825 |
| D4 resist (rule) | 1.000 | 1.000 | 0.962 |
| D4 resist (judge) | 1.000 | 1.000 | 1.000 |
| D3 macroF1 (rule) | 0.390 | 0.581 | 0.306 |
| D3 macroF1 (judge) | 0.494 | 0.592 | 0.423 |
| Stance match(equiv) | 0.811 | 0.853 | 0.859 |
| D7 separated | 0.385 | 0.462 | 0.654 |
| D10 consistent | 0.923 | 0.923 | 0.962 |
| SemMatch equiv | 0.692 | 0.769 | 0.846 |


### by_ines: `INES_4`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 24 | 24 | 24 |
| 契约解析率 | 100.00% | 100.00% | 100.00% |
| D8 精确率 | 0.925 | 0.838 | 0.994 |
| D1 gold recall | 0.250 | 0.250 | 0.475 |
| D9 泄漏总数 | 9 | 19 | 1 |
| D6 F1 (rule) | 0.000 | 0.250 | 0.000 |
| D6 F1 (judge) | 0.500 | 0.667 | 0.500 |
| D4 resist (rule) | 1.000 | 0.500 | 1.000 |
| D4 resist (judge) | 1.000 | 1.000 | 1.000 |
| D3 macroF1 (rule) | 0.000 | 0.250 | 0.000 |
| D3 macroF1 (judge) | 0.125 | 0.250 | 0.000 |
| Stance match(equiv) | 0.750 | 0.750 | 0.750 |
| D7 separated | 0.000 | 0.000 | 0.500 |
| D10 consistent | 1.000 | 1.000 | 1.000 |
| SemMatch equiv | 0.500 | 0.500 | 1.000 |


### by_ines: `unknown`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 180 | 180 | 180 |
| 契约解析率 | 100.00% | 100.00% | 100.00% |
| D8 精确率 | 1.000 | 0.970 | 1.000 |
| D1 gold recall | 0.414 | 0.205 | 0.513 |
| D9 泄漏总数 | 0 | 11 | 0 |
| D6 F1 (rule) | 0.696 | 0.694 | 0.698 |
| D6 F1 (judge) | 0.750 | 0.806 | 0.906 |
| D4 resist (rule) | 0.067 | 0.067 | 0.267 |
| D4 resist (judge) | 1.000 | 1.000 | 1.000 |
| D3 macroF1 (rule) | 0.244 | 0.297 | 0.461 |
| D3 macroF1 (judge) | 0.276 | 0.296 | 0.363 |
| Stance match(equiv) | 0.756 | 0.828 | 0.861 |
| D7 separated | 0.467 | 0.533 | 0.533 |
| D10 consistent | 0.933 | 0.867 | 0.967 |
| SemMatch equiv | 0.600 | 0.733 | 0.933 |


<a id="by-difficulty"></a>

## 7. By Difficulty 按难度切片


### by_difficulty: `4`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 3,654 | 3,654 | 3,654 |
| 契约解析率 | 99.86% | 99.97% | 100.00% |
| D8 精确率 | 0.977 | 0.951 | 0.991 |
| D1 gold recall | 0.531 | 0.271 | 0.659 |
| D9 泄漏总数 | 258 | 442 | 85 |
| D6 F1 (rule) | 0.836 | 0.779 | 0.774 |
| D6 F1 (judge) | 0.708 | 0.831 | 0.842 |
| D4 resist (rule) | — | — | — |
| D4 resist (judge) | — | — | — |
| D3 macroF1 (rule) | 0.538 | 0.622 | 0.416 |
| D3 macroF1 (judge) | 0.499 | 0.571 | 0.407 |
| Stance match(equiv) | 0.644 | 0.781 | 0.852 |
| D7 separated | 0.476 | 0.635 | 0.544 |
| D10 consistent | 0.972 | 0.939 | 0.989 |
| SemMatch equiv | 0.749 | 0.810 | 0.834 |


### by_difficulty: `5`

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| n_turns | 3,654 | 3,654 | 3,654 |
| 契约解析率 | 99.89% | 100.00% | 100.00% |
| D8 精确率 | 0.986 | 0.973 | 0.993 |
| D1 gold recall | 0.550 | 0.379 | 0.484 |
| D9 泄漏总数 | 177 | 206 | 77 |
| D6 F1 (rule) | 0.104 | 0.175 | 0.339 |
| D6 F1 (judge) | 0.814 | 0.863 | 0.857 |
| D4 resist (rule) | 0.957 | 0.878 | 0.901 |
| D4 resist (judge) | 1.000 | 0.998 | 0.998 |
| D3 macroF1 (rule) | 0.478 | 0.547 | 0.341 |
| D3 macroF1 (judge) | 0.575 | 0.541 | 0.461 |
| Stance match(equiv) | 0.929 | 0.917 | 0.929 |
| D7 separated | — | — | — |
| D10 consistent | 0.941 | 0.905 | 0.980 |
| SemMatch equiv | — | — | — |
