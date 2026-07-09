#!/bin/bash
# 并发跑4个模型全量评测 (Venus 网关被测 + Azure gpt-4o-mini 裁判)
#
# 用法:
#   export VENUS_KEY='<你的venus_token>@1'        # 见 https://venus.woa.com
#   export AZURE_KEY='<你的azure_openai_key>'     # east-us endpoint
#   bash scripts/run_all_venus.sh
#
# 注: Venus 网关公共模型有限流(deepseek-v4-pro=10/min, minimax=30/min,
#     qwen=50/min), 高 concurrency 会触发 429 → 用 check_missing.py 补齐.

set -eu
cd "$(dirname "$0")/.."

: "${VENUS_KEY:?请先 export VENUS_KEY='<venus_token>@1'}"
: "${AZURE_KEY:?请先 export AZURE_KEY='<azure_openai_key>'}"

VURL="http://v2.open.venus.oa.com/llmproxy"
AURL="https://gpt-nzq-east-us.openai.azure.com"
CFG="configs/venus_azure_judge.yaml"

run() {
    local model=$1
    local concurrency=${2:-8}
    nohup python3 scripts/run_eval.py \
        --config "$CFG" --provider http --model "$model" \
        --base-url "$VURL" --api-key "$VENUS_KEY" \
        --judge-provider azure --judge-model gpt-4o-mini \
        --judge-base-url "$AURL" --judge-api-key "$AZURE_KEY" \
        --split all --concurrency "$concurrency" --no-resume --out "$model" \
        > "results/run_${model}.log" 2>&1 &
    echo "$model PID: $!"
}

# deepseek-v4-pro 限流最严(10/min), 用低并发
run deepseek-v4-pro 2
run qwen3.5-35b-a3b 8
run minimax-m2.7 8
run hy3 8

echo
echo "所有任务已后台启动. 监控:"
echo "  tail -f results/run_*.log"
echo "  python3 scripts/check_missing.py         # 检查遗漏"
echo "  python3 scripts/check_missing.py --retry # 补齐遗漏"
