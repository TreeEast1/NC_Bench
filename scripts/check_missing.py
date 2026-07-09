#!/usr/bin/env python3
"""检查评测结果中遗漏的对话，并支持重试。

用法:
  # 检查所有模型的遗漏
  python scripts/check_missing.py

  # 检查指定模型
  python scripts/check_missing.py --model deepseek-v4-pro

  # 重试遗漏的对话（用 resume 模式，只跑缺失的）
  python scripts/check_missing.py --retry --model deepseek-v4-pro
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nc_bench.data import load_dialogues  # noqa: E402


def get_all_dialogue_ids(data_path: str, split: str = "all",
                         templates=None) -> set[str]:
    """获取数据集中所有 dialogue_id。"""
    dialogues = load_dialogues(ROOT / data_path, split=split,
                               templates=templates, limit=None)
    return {d.dialogue_id for d in dialogues}


def get_done_ids(trace_path: Path) -> set[str]:
    """从 trace.jsonl 中读取已完成的 dialogue_id。"""
    if not trace_path.exists():
        return set()
    done = set()
    for line in trace_path.read_text(encoding="utf-8").strip().split("\n"):
        if not line:
            continue
        try:
            d = json.loads(line)
            done.add(d.get("dialogue_id"))
        except json.JSONDecodeError:
            continue
    return done


def check_model(model_dir: Path, all_ids: set[str]) -> tuple[set[str], set[str]]:
    """检查单个模型，返回 (已完成, 缺失)。"""
    trace_path = model_dir / "trace.jsonl"
    done = get_done_ids(trace_path)
    missing = all_ids - done
    return done, missing


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", default=None, help="只检查指定模型")
    p.add_argument("--retry", action="store_true", help="重试遗漏的对话")
    p.add_argument("--data-path", default="data/processed/laka_dialogbench_1218.jsonl")
    p.add_argument("--split", default="all")
    p.add_argument("--config", default="configs/venus_azure_judge.yaml")
    args = p.parse_args()

    import yaml
    cfg = yaml.safe_load(Path(ROOT / args.config).read_text())
    templates = cfg["data"].get("templates")

    all_ids = get_all_dialogue_ids(args.data_path, args.split, templates)
    print(f"数据集: {len(all_ids)} 个对话 (split={args.split})\n")

    results_dir = ROOT / "results"
    model_dirs = []
    if args.model:
        model_dirs = [results_dir / args.model]
    else:
        for d in sorted(results_dir.iterdir()):
            if d.is_dir() and (d / "trace.jsonl").exists():
                if not d.name.startswith("_") and not d.name.startswith("cache"):
                    model_dirs.append(d)

    all_missing: dict[str, set[str]] = {}
    for md in model_dirs:
        done, missing = check_model(md, all_ids)
        if not done and not missing:
            continue
        pct = len(done) / len(all_ids) * 100 if all_ids else 0
        status = "✅ 完整" if not missing else f"❌ 缺 {len(missing)}"
        print(f"  {md.name}: {len(done)}/{len(all_ids)} ({pct:.1f}%) {status}")
        if missing:
            all_missing[md.name] = missing
            # 写入缺失列表文件
            miss_file = md / "missing_dialogues.json"
            miss_file.write_text(
                json.dumps(sorted(missing), ensure_ascii=False, indent=2),
                encoding="utf-8")
            print(f"    缺失列表已写入: {miss_file}")
            # 显示前10个
            for mid in sorted(missing)[:10]:
                print(f"      - {mid}")
            if len(missing) > 10:
                print(f"      ... 还有 {len(missing) - 10} 个")

    if not all_missing:
        print("\n所有模型结果完整，无遗漏！")
        return

    if args.retry:
        print(f"\n=== 重试遗漏对话 ===")
        import subprocess
        import os
        venus_key = os.environ.get("VENUS_KEY", "")
        azure_key = os.environ.get("AZURE_KEY", "")
        if not venus_key or not azure_key:
            # 尝试从环境变量读
            venus_key = os.environ.get("ENV_VENUS_OPENAPI_SECRET_ID", "")
            if venus_key:
                venus_key = venus_key + "@1"

        for model_name, missing in all_missing.items():
            print(f"\n--- 重试 {model_name}: {len(missing)} 个遗漏 ---")
            # 用 resume 模式重跑（不加 --no-resume）
            # resume 会跳过 trace.jsonl 中已有的对话，只跑缺失的
            cmd = [
                sys.executable, "scripts/run_eval.py",
                "--config", args.config,
                "--provider", "http",
                "--model", model_name,
                "--base-url", "http://v2.open.venus.oa.com/llmproxy",
                "--api-key", venus_key,
                "--judge-provider", "azure",
                "--judge-model", "gpt-4o-mini",
                "--judge-base-url", "https://gpt-nzq-east-us.openai.azure.com",
                "--judge-api-key", azure_key,
                "--split", args.split,
                "--concurrency", "2",  # 低并发避免再次限流
                "--out", model_name,
            ]
            print(f"  命令: {' '.join(cmd[:6])} ... (concurrency=2)")
            result = subprocess.run(cmd, cwd=str(ROOT))
            if result.returncode != 0:
                print(f"  ⚠ 重试退出码非0: {result.returncode}")

        # 重试后再检查一次
        print(f"\n=== 重试后再次检查 ===")
        still_missing = {}
        for md in model_dirs:
            if md.name in all_missing:
                done, missing = check_model(md, all_ids)
                if missing:
                    still_missing[md.name] = missing
                    print(f"  {md.name}: 仍缺 {len(missing)} 个")
                    for mid in sorted(missing):
                        print(f"    - {mid}")
                else:
                    print(f"  {md.name}: ✅ 全部补齐")

        if still_missing:
            print(f"\n⚠ 以下模型仍有遗漏（建议手动检查或稍后重试）:")
            for name, missing in still_missing.items():
                print(f"  {name}: {len(missing)} 个")
        else:
            print(f"\n✅ 所有遗漏已补齐！")


if __name__ == "__main__":
    main()
