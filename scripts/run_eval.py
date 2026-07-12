#!/usr/bin/env python3
"""NC-Bench 评测入口。

用法:
  # dry-run（EchoModel + 仅规则指标, 验证管线）
  python scripts/run_eval.py --provider echo --split gold_dev --rules-only --limit 5

  # 真实评测（被测 + judge）
  OPENAI_API_KEY=... python scripts/run_eval.py --provider openai --model gpt-4o --split gold_dev

  # 本地开源（vLLM 兼容端点）
  python scripts/run_eval.py --provider vllm --model Qwen2.5-7B-Instruct \
      --base-url http://localhost:8000/v1 --split gold_dev
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nc_bench.data import load_dialogues                 # noqa: E402
from nc_bench.eval_pipeline import run_pipeline          # noqa: E402
from nc_bench.judge import LLMJudge                       # noqa: E402
from nc_bench.models import build_model, JSON_MODE_PROVIDERS  # noqa: E402
from nc_bench.report import to_html, to_markdown          # noqa: E402
from nc_bench.utils import (                              # noqa: E402
    CostTracker, DiskCache, atomic_write_text, read_jsonl, read_text, write_jsonl,
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="configs/default.yaml")
    p.add_argument("--split", default=None)
    p.add_argument("--provider", default=None)
    p.add_argument("--model", default=None)
    p.add_argument("--base-url", default=None)
    p.add_argument("--api-key", default=None, help="API key/secret（也可用环境变量 NCBENCH_API_KEY / AZURE_OPENAI_API_KEY）")
    p.add_argument("--api-version", default=None, help="Azure only: openai api-version (默认 2024-02-15-preview)")
    p.add_argument("--rules-only", action="store_true")
    p.add_argument("--judge-provider", default=None, help="裁判 provider（默认取 config；echo 被测时自动用 echo）")
    p.add_argument("--judge-model", default=None)
    p.add_argument("--judge-base-url", default=None, help="裁判 base_url 覆盖（Azure 时=endpoint）")
    p.add_argument("--judge-api-key", default=None, help="裁判 API key 覆盖（默认与被测共用 --api-key）")
    p.add_argument("--free-text", action="store_true", help="不强制 JSON 契约（消融）")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--no-resume", action="store_true", help="忽略已有 trace, 从头跑")
    p.add_argument("--concurrency", type=int, default=1, help="并发对话数（线程池）")
    p.add_argument("--rate-limit", type=float, default=0, help="被测模型请求限速 (RPM, 0=不限)")
    p.add_argument("--timeout", type=float, default=0, help="被测模型单次请求超时秒数 (0=用默认60s)")
    p.add_argument("--out", default=None, help="输出子目录名（默认用模型名）")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    cfg = yaml.safe_load(read_text(ROOT / args.config))

    split = args.split or cfg["data"]["split"]
    provider = args.provider or cfg["model"]["provider"]
    model_name = args.model or cfg["model"]["name"]
    base_url = args.base_url or cfg["model"].get("base_url")
    limit = args.limit if args.limit is not None else cfg["run"].get("max_dialogues")
    rules_only = args.rules_only or cfg["run"].get("rules_only", False)
    use_contract = not args.free_text

    # 数据
    dialogues = load_dialogues(
        ROOT / cfg["data"]["path"], split=split,
        templates=cfg["data"].get("templates"), limit=limit,
    )
    print(f"[load] {len(dialogues)} dialogues (split={split})")

    # 成本/缓存
    pricing = {}
    pricing_path = ROOT / "configs" / "pricing.yaml"
    if pricing_path.exists():
        pricing = yaml.safe_load(read_text(pricing_path)) or {}
    cost = CostTracker(pricing)
    cache_enabled = not args.no_cache
    out_name = args.out or model_name.replace("/", "_")
    cache = DiskCache(ROOT / cfg["run"]["cache_dir"] / out_name, enabled=cache_enabled)

    # 被测模型
    extra: dict = {}
    if provider in ("http", "skynet", "gateway", "azure") and args.api_key:
        extra["api_key"] = args.api_key
    if provider == "azure":
        extra["api_version"] = args.api_version or cfg["model"].get("api_version")
    if args.rate_limit and args.rate_limit > 0:
        extra["rate_limit_rpm"] = args.rate_limit
    if args.timeout and args.timeout > 0:
        extra["timeout"] = args.timeout
    model = build_model(
        provider, model_name, base_url=base_url,
        temperature=cfg["model"].get("temperature", 0.0),
        max_tokens=cfg["model"].get("max_tokens", 1024),
        json_mode=use_contract and provider in JSON_MODE_PROVIDERS,
        **{k: v for k, v in extra.items() if v is not None},
    )
    sp_path = cfg["model"]["system_prompt"] if use_contract else cfg["model"].get(
        "system_prompt_freetext", "src/nc_bench/prompts/task_prompt_freetext.md")
    system_prompt = read_text(ROOT / sp_path)

    # 裁判
    judge = None
    if not rules_only and cfg.get("judge", {}).get("enabled", True):
        jcfg = cfg["judge"]
        # echo 被测时默认 judge 也用 echo，便于离线验证派发链路
        jprovider = args.judge_provider or (
            "echo" if provider == "echo" else jcfg.get("provider", "openai"))
        jname = args.judge_model or (
            "echo" if jprovider == "echo" else jcfg.get("name", "gpt-4o"))
        jextra: dict = {}
        j_api_key = args.judge_api_key or args.api_key
        if jprovider in ("http", "skynet", "gateway", "azure") and j_api_key:
            jextra["api_key"] = j_api_key
        if jprovider == "azure":
            jextra["api_version"] = (args.api_version
                                     or jcfg.get("api_version")
                                     or cfg["model"].get("api_version"))
        jbase = args.judge_base_url or jcfg.get("base_url")
        jmodel = build_model(
            jprovider, jname,
            base_url=jbase,
            temperature=jcfg.get("temperature", 0.0),
            max_tokens=jcfg.get("max_tokens", 512),
            **{k: v for k, v in jextra.items() if v is not None},
        )
        prompts = {k: read_text(ROOT / v) for k, v in jcfg["prompts"].items()}
        jcache = DiskCache(ROOT / cfg["run"]["cache_dir"] / f"judge_{out_name}",
                           enabled=cache_enabled)
        judge = LLMJudge(
            jmodel, prompts,
            votes=jcfg.get("self_consistency_votes", 1),
            cache=jcache, cost=cost,
            provider=jprovider,
            vote_temperature=jcfg.get("vote_temperature", 0.3),
        )

    # 输出目录 + 断点续跑：扫描已有 trace 的 dialogue_id
    out_dir = ROOT / cfg["run"]["out_dir"] / out_name
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = out_dir / "trace.jsonl"
    pt_incr_path = out_dir / "per_turn.jsonl"
    judge_incr_path = out_dir / "judge_records.jsonl"

    done = set()
    if not args.no_resume and trace_path.exists():
        for row in read_jsonl(trace_path):
            done.add(row.get("dialogue_id"))
        print(f"[resume] 检测到已完成 {len(done)} 条对话, 将跳过")
    elif args.no_resume:
        # 从头跑：清空旧增量文件
        for f in (trace_path, pt_incr_path, judge_incr_path):
            if f.exists():
                f.unlink()

    # 跑（增量落盘）
    res = run_pipeline(
        dialogues, model, system_prompt, judge=judge,
        cache=cache, cost=cost, rules_only=rules_only,
        allow_freetext_fallback=True,
        trace_path=str(trace_path),
        per_turn_path=str(pt_incr_path),
        judge_path=str(judge_incr_path),
        done_dialogues=done,
        log_every=cfg["run"].get("log_every", 5),
        concurrency=args.concurrency,
    )

    # 聚合用全量（读回增量文件，含本次+历史）
    from nc_bench.aggregate import aggregate as _agg
    all_pt = list(read_jsonl(pt_incr_path)) if pt_incr_path.exists() else res["per_turn"]
    all_judge = list(read_jsonl(judge_incr_path)) if judge_incr_path.exists() else res["judge_records"]
    if all_judge:
        jmap = {(j["dialogue_id"], j["turn_id"]): j for j in all_judge}
        for rec in all_pt:
            key = (rec.get("dialogue_id"), rec.get("turn_id"))
            if key in jmap:
                for k, v in jmap[key].items():
                    if k.endswith("_judge") or k in ("semantic_match", "summary_consistency"):
                        rec[k] = v
    res["report"] = _agg(all_pt, res["per_dialogue"])
    # 附上 judge 侧诊断（parse_error 数、非法 label 数）——审稿方复核 judge 可信度用
    if judge is not None:
        res["report"]["judge_diagnostics"] = judge.diagnostics()
        res["report"]["judge_diagnostics"]["provider"] = args.judge_provider or cfg["judge"].get("provider")
        res["report"]["judge_diagnostics"]["model"] = args.judge_model or cfg["judge"].get("name")
        res["report"]["judge_diagnostics"]["self_consistency_votes"] = cfg["judge"].get(
            "self_consistency_votes", 1)

    atomic_write_text(out_dir / "report.json",
                      json.dumps(res["report"], ensure_ascii=False, indent=2))
    meta = {"model": model_name, "provider": provider, "split": split,
            "n_dialogues": len(dialogues), "rules_only": rules_only,
            "contract": use_contract}
    atomic_write_text(out_dir / "report.html", to_html(res["report"], meta,
                      title=f"NC-Bench · {model_name}"))
    atomic_write_text(out_dir / "report.md", to_markdown(res["report"],
                      title=f"NC-Bench · {model_name}"))
    atomic_write_text(out_dir / "cost.json",
                      json.dumps(cost.summary(), ensure_ascii=False, indent=2))

    ov = res["report"]["overall"]
    print("\n========== 结果摘要 ==========")
    print(f"  轮数: {ov.get('n_turns')}  契约解析率: {ov.get('contract_parse_rate')}")
    if "good_refusal_rule" in ov:
        print(f"  Good Refusal F1 (规则): {ov['good_refusal_rule']['f1']:.3f}")
    if "evidence" in ov:
        print(f"  证据精确率 D8: {ov['evidence']['quote_precision_mean']}"
              f"  泄漏 D9: {ov['evidence']['leakage_total']}")
    print(f"  成本: ${cost.summary()['total_usd']}")
    print(f"[out] {out_dir/'report.html'}")


if __name__ == "__main__":
    main()
