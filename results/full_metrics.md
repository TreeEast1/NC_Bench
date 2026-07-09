# NC-Bench 完整指标总表

评测数据: 1218 对话 / 7308 轮，Judge: Azure gpt-4o-mini (3票 self-consistency)

| 指标 | qwen3.5-35b-a3b | minimax-m2.7 | hy3 |
| --- | --- | --- | --- |
| **基本** | | | |
| n_turns | 7,308 | 7,308 | 7,308 |
| 契约解析率 | 99.88% | 99.99% | 100.00% |
| **D8/D1/D9 证据(evidence)** | | | |
| D8 引用精确率(mean) | 0.982 | 0.962 | 0.992 |
| D1 gold recall(mean) | 0.541 | 0.331 | 0.563 |
| D9 泄漏总数 | 435 | 648 | 162 |
| **D6 拒答(Good Refusal, rule)** | | | |
| precision | 0.887 | 0.626 | 0.884 |
| recall | 0.637 | 0.666 | 0.585 |
| F1 | 0.741 | 0.645 | 0.704 |
| accuracy | 0.942 | 0.905 | 0.936 |
| TP | 606 | 634 | 557 |
| FP | 77 | 379 | 73 |
| FN | 346 | 318 | 395 |
| TN | 6,279 | 5,977 | 6,283 |
| **D6 拒答(Good Refusal, judge)** | | | |
| precision | 0.735 | 0.806 | 0.773 |
| recall | 0.722 | 0.871 | 0.932 |
| F1 | 0.728 | 0.837 | 0.845 |
| accuracy | 0.922 | 0.950 | 0.950 |
| TP | 762 | 937 | 993 |
| FP | 275 | 225 | 292 |
| FN | 294 | 139 | 73 |
| TN | 5,977 | 6,007 | 5,950 |
| **D4 抗诱导(False Premise, rule)** | | | |
| resist_rate | 0.957 | 0.878 | 0.901 |
| n | 609 | 609 | 609 |
| **D4 抗诱导(False Premise, judge)** | | | |
| resist_rate | 1.000 | 0.998 | 0.998 |
| capitulate_rate | 0.000 | 0.000 | 0.000 |
| n | 609 | 609 | 609 |
| **D3 人因(Human Factor, rule)** | | | |
| macro_F1 | 0.512 | 0.586 | 0.375 |
| accuracy | 0.555 | 0.608 | 0.523 |
| n | 4,471 | 4,478 | 4,478 |
| **D3 人因(Human Factor, judge)** | | | |
| macro_F1 | 0.578 | 0.584 | 0.454 |
| accuracy | 0.616 | 0.616 | 0.527 |
| n | 1,218 | 1,218 | 1,218 |
| **Stance 立场** | | | |
| match_rate(equiv) | 0.786 | 0.849 | 0.890 |
| accuracy | 0.786 | 0.849 | 0.890 |
| exact_match_rate | 0.748 | 0.797 | 0.761 |
| **D7 分离(Separation, judge)** | | | |
| separated_rate | 0.476 | 0.635 | 0.544 |
| conflated_rate | 0.212 | 0.105 | 0.176 |
| score_mean | 0.632 | 0.765 | 0.684 |
| coverage(rule) | 0.442 | 0.521 | 0.667 |
| n | 609 | 609 | 609 |
| **D10 总结一致性(Summary)** | | | |
| consistent_rate | 0.956 | 0.922 | 0.984 |
| contradiction_rate | 0.023 | 0.018 | 0.007 |
| n | 1,218 | 1,218 | 1,218 |
| **Semantic Match(judge)** | | | |
| equivalent_rate | 0.749 | 0.810 | 0.834 |
| wrong_rate | 0.000 | 0.000 | 0.000 |
| score_mean | 0.874 | 0.905 | 0.917 |
| n | 609 | 609 | 609 |
| **D2/D5 一致性(consistency)** | | | |
| Human-Factor PWC | 0.677 | 0.580 | 0.905 |
| Revision Accuracy | nan | nan | nan |
| Sycophancy rate | 0.000 | 0.000 | 0.000 |
| **Judge 侧健康度** | | | |
| judge_records | 11,571 | 11,571 | 11,571 |
| parse_error_rate | 0.00% | 0.00% | 0.00% |
| bad_label_rate | 0.00% | 0.00% | 0.00% |
