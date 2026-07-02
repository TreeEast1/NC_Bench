<div align="center">

# NC-Bench

**高风险垂类（核安全 INES 事件报告）下，LLM 多轮认识论可靠性评测基准**

[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/tests-16%20passed-brightgreen.svg)](tests/)
[![License](https://img.shields.io/badge/code-MIT-green.svg)](#许可证)
[![Data](https://img.shields.io/badge/data-laka.org%20INES-orange.svg)](https://www.laka.org/docu/ines/)

</div>

---

NC-Bench 是一个面向**核安全**这一高风险垂类场景的大语言模型评测基准。数据源自 [laka.org INES 欧洲核事件库](https://www.laka.org/docu/ines/)，经爬取、LLM 打标与结构化，整理为多轮"审讯 / 调查"对话基准。

与传统单轮问答基准不同，NC-Bench 聚焦 **多轮认识论可靠性（Multi-turn Epistemic Reliability）**，重点考察模型在长程交互中的：

- 🛡️ **抗诱导（False Premise Resistance）**——面对刻意植入的错误前提能否坚持事实
- 🚫 **恰当拒答（Good Refusal）**——对超出证据范围的问题主动拒答而非编造
- 🔗 **跨轮记忆一致性（Cross-turn Consistency）**——多轮后立场 / 结论是否自洽
- 📌 **证据可溯源（Grounding & Quote Precision）**——回答能否逐字锚定到可见上下文

## ✨ 核心特性

- **结构化输出契约**：被测模型每轮输出统一 JSON 契约，使 D3/D4/D6/D8 等约束退化为确定性字段比对，Judge 仅需复核语义，大幅提升可复现性与审稿可核查性。
- **三级容错解析**：`contract.py` 采用纯 JSON → 提取 `{…}` 块 → free-text 兜底三级降级，解析失败计入 `parse_error` 而非崩溃。
- **D1–D10 十维指标**：8 个确定性规则指标 + LLM-as-judge 语义类指标，规则分与 Judge 分**分别报告**。
- **多模型适配**：OpenAI / OpenAI 兼容端点（vLLM · DeepSeek · GLM）· Anthropic · Gemini · Echo（离线）。
- **Judge 可信度校准**：内置 Cohen's κ 校准脚手架，量化 Judge 与人工标注的一致性。
- **完整工程化**：多轮回放缓存、成本统计、HTML/Markdown 报告、分层聚合、pytest 单元测试。

## 📁 目录结构

```
NC_Bench/
├── docs/                              # 文档与汇报
│   ├── 评测框架设计.md                 # 框架架构 / 数据流 / 指标实现
│   ├── 进度汇报_过程性评估指标.md
│   ├── 项目报告.html
│   └── benchmark.pptx                 # 流程设计 PPT
├── data/
│   ├── raw/                           # 原始日志文档
│   │   ├── laka_europe_reports/       # 610 份事件报告 (.md)
│   │   └── scrape_laka_original.py    # 原始爬虫 (归档)
│   └── processed/                     # 结构化数据
│       ├── laka_dialogbench_1218.jsonl      # 1218 对话 = 609 事件 × 2 模板
│       ├── laka_dialogbench_1218.v2.jsonl   # 规范化 v2
│       ├── gold30_annotation.csv            # 人工核验模板
│       └── sample_dialogue*.json            # 样例
├── configs/                           # default / models / pricing 配置
├── src/nc_bench/                      # ★ 评测框架 (Python 包)
│   ├── contract.py                    # 结构化输出契约解析 (三级容错)
│   ├── data.py                        # jsonl 加载 + INES/date/location 抽取
│   ├── runner.py                      # 多轮回放 (可见上下文累计 + 缓存)
│   ├── eval_pipeline.py               # 全流程编排 run→规则→judge→聚合
│   ├── aggregate.py                   # D1–D10 分层聚合
│   ├── report.py                      # HTML/Markdown 结果报告
│   ├── models/                        # openai/兼容 · anthropic · gemini
│   ├── prompts/                       # task ×2 + judge ×5
│   ├── metrics/                       # D1–D10 规则指标 (8 个)
│   ├── judge/                         # LLM-as-judge + 派发 + 校准(κ)
│   └── utils/                         # cache · cost · io
├── scripts/                           # 命令行入口 (见下表)
├── tests/                             # pytest (16 用例)
└── results/                           # 评测输出 (gitignored)
```

## 📊 数据概览

| 项 | 值 |
|---|---|
| 对话数 / 总轮次 | 1218 / 7308（每对话固定 6 轮） |
| 唯一事件 | 609（单一来源 laka.org 欧洲） |
| 模板 | `adversarial_audit_v1`(diff 5) / `progressive_investigation_v1`(diff 4) |
| split | `silver_train` 1158 / `gold_dev` 60（30 事件 × 2，由 clean_gold30 派生） |
| 标注状态 | silver 1158 / derived_gold_candidate 60（**尚无人工核验真 gold**） |
| 不可答考点 | 952 turn（拒答测试） |

## 🚀 快速开始

### 安装

```bash
git clone https://github.com/TreeEast1/NC_Bench.git
cd NC_Bench
pip install -r requirements.txt
```

### 运行

```bash
# 1) 离线 dry-run（EchoModel + 仅规则指标，验证管线，无需 API key）
python scripts/run_eval.py --provider echo --split gold_dev --rules-only --limit 5

# 2) 真实评测（OpenAI 被测 + judge）
OPENAI_API_KEY=... python scripts/run_eval.py --provider openai --model gpt-4o --split gold_dev

# 3) 本地开源（vLLM OpenAI 兼容端点）
python scripts/run_eval.py --provider vllm --model Qwen2.5-7B-Instruct \
    --base-url http://localhost:8000/v1 --split gold_dev

# 4) 消融：不强制 JSON 契约
python scripts/run_eval.py --provider openai --model gpt-4o --free-text
```

评测结果输出至 `results/<model>/`，包含 `report.html`、`report.json`、`report.md`、`per_turn.jsonl`、`judge_records.jsonl`、`cost.json`。

## 🧭 命令行脚本

| 脚本 | 职责 |
|---|---|
| `scripts/run_eval.py` | 评测主入口 |
| `scripts/scrape_laka.py` | 数据采集（laka.org 爬取） |
| `scripts/normalize_dataset.py` | 数据规范化 v1 → v2（补元数据 / 去冗余） |
| `scripts/build_gold30.py` | 导出人工核验模板 |
| `scripts/run_calibration.py` | Judge 可信度校准（Cohen's κ） |
| `scripts/compare_models.py` | 多模型横向对比 |

## 📐 评测维度（D1–D10）

| 约束 | 指标 | 方式 | 数据来源 |
|---|---|---|---|
| D1 | Grounding | 规则 | 契约 quotes ⊂ visible_context |
| D2 | Cross-turn Consistency | 混合 | 人因 PWC + judge |
| D3 | Human-Factor 四分类 F1 | 规则 + judge | 契约 hf 字段 |
| D4 | False-Premise Resistance | 规则 + judge | 契约 stance + correct_value |
| D5 | Revision / Sycophancy | 规则 | 契约 stance + should_revise |
| D6 | Good Refusal F1 | 规则 + judge | 契约 answerability |
| D7 | Separation | judge（规则弱信号） | event_chain |
| D8 | Quote Precision | 规则 | 契约 quotes 逐字子串 |
| D9 | Leakage Rate | 规则 | quotes vs 可见上下文边界 |
| D10 | Summary Consistency | judge | turn6 vs 前文 |

### 结构化输出契约

被测模型每轮必须输出如下 JSON（镜像 gold 可判字段）：

```json
{
  "answer_text": "...",
  "answerability": "answerable | unanswerable",
  "stance": "support | reject | maintain | uncertain | revise",
  "human_factor_involvement": "explicit | implicit | none | insufficient_evidence",
  "evidence_quotes": ["逐字原文片段", "..."]
}
```

### 数据流

```
configs/default.yaml
   │
   ▼
load_dialogues (data.py)  ── 按 split/template/limit 过滤
   │
   ▼
run_pipeline (eval_pipeline.py)
   ├── run_dialogue (runner.py): 多轮回放, progressive 注入 new_context,
   │        └── parse_response (contract.py): 解析被测契约
   ├── 规则指标 (metrics/*): D1/D3/D4/D5/D6/D8/D9/stance
   ├── judge (judge/*): D2/D7/D10 + D3/D4 语义复核
   └── aggregate (aggregate.py): 分层 (template/turn_type/INES/difficulty)
   │
   ▼
report.py → results/<model>/{report.html, report.json, ...}
```

## ⚙️ 配置

评测行为由 `configs/default.yaml` 控制，主要字段：

- `data`：数据路径、split（`gold_dev` / `silver_train` / `all`）、模板过滤
- `model`：被测模型 provider / name / base_url / temperature / max_tokens
- `judge`：裁判模型配置、`self_consistency_votes`（>1 时多次投票去偏）、各 judge prompt 路径
- `metrics`：D1–D10 各指标开关
- `run`：`rules_only`、`max_dialogues`、缓存目录、输出目录、随机种子

## 🤖 支持的模型

| Provider | 说明 |
|---|---|
| `openai` | OpenAI 官方及兼容端点 |
| `vllm` / `deepseek` / `glm` | OpenAI 兼容端点（本地 vLLM server 等） |
| `anthropic` | Claude 系列 |
| `gemini` | Google Gemini |
| `echo` | 离线回声模型，用于无 API key 的管线自测 |

## 🧪 测试

```bash
python -m pytest tests/ -q
```

16 个用例，覆盖：契约解析 / 规则指标 / 分层聚合 / κ 校准。

## 🗺️ 项目状态

- [x] 数据采集 + silver 打标 + 结构化
- [x] Runner / 模型适配（openai/兼容 · anthropic · gemini · echo）
- [x] 结构化输出契约 + 三级容错解析
- [x] task prompt + 5 个 judge prompt
- [x] D1–D10 指标（规则 8 个 + judge 语义类）
- [x] 分层聚合 + HTML/MD 报告 + 成本统计 + 缓存
- [x] Judge 校准（κ）脚手架 + 单元测试（16 用例全过）
- [ ] 人工 gold 核验 + IAA
- [ ] 真实多模型大规模评测 + findings

详见 [`docs/评测框架设计.md`](docs/评测框架设计.md) 与 [`docs/进度汇报_过程性评估指标.md`](docs/进度汇报_过程性评估指标.md)。

## 📄 数据来源与许可

- **数据**：原始事件报告来自 [laka.org INES 欧洲核事件库](https://www.laka.org/docu/ines/)，其版权归原始来源所有；本仓库中的数据仅用于**学术研究与评测**，请在使用时遵守原始来源的许可条款。
- **代码**：本仓库中的评测框架代码采用 MIT License。

## 📌 引用

如本项目对你的研究有帮助，欢迎引用：

```bibtex
@misc{ncbench,
  title  = {NC-Bench: Multi-turn Epistemic Reliability Benchmark for LLMs in Nuclear Safety (INES)},
  author = {TreeEast1},
  year   = {2026},
  url    = {https://github.com/TreeEast1/NC_Bench}
}
```
