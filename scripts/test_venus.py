#!/usr/bin/env python3
"""快速测试 Venus 网关连通性 + 三个被测模型是否可用。

用法:
  export ENV_VENUS_OPENAPI_SECRET_ID='你的token'
  python scripts/test_venus.py
"""
from __future__ import annotations

import json
import os
import sys
import time

import requests

URL = "http://v2.open.venus.oa.com/llmproxy/chat/completions"
MODELS = ["glm-5.2", "deepseek-v4-pro", "qwen3.5-35b-a3b"]


def test_model(token: str, model: str) -> bool:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "Reply with exactly: OK"},
        ],
        "temperature": 0.0,
        "max_tokens": 16,
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }
    try:
        t0 = time.time()
        resp = requests.post(URL, headers=headers, json=payload, timeout=30)
        dt = time.time() - t0
        if resp.status_code != 200:
            print(f"  ❌ {model}: HTTP {resp.status_code} ({dt:.1f}s)")
            try:
                err = resp.json()
                print(f"     {json.dumps(err, ensure_ascii=False)[:300]}")
            except Exception:
                print(f"     {resp.text[:300]}")
            return False
        body = resp.json()
        content = body["choices"][0]["message"].get("content", "")
        usage = body.get("usage", {})
        print(f"  ✅ {model}: '{content[:50]}'  "
              f"(in={usage.get('prompt_tokens')}, out={usage.get('completion_tokens')}, {dt:.1f}s)")
        return True
    except Exception as e:
        print(f"  ❌ {model}: {e}")
        return False


def main() -> None:
    secret = os.environ.get("ENV_VENUS_OPENAPI_SECRET_ID")
    if not secret:
        print("ERROR: 环境变量 ENV_VENUS_OPENAPI_SECRET_ID 未设置")
        sys.exit(1)
    token = secret + "@1"
    print(f"[venus] 端点: {URL}")
    print(f"[venus] token: {secret[:6]}...{secret[-4:]}@1\n")

    ok = 0
    for m in MODELS:
        if test_model(token, m):
            ok += 1
    print(f"\n结果: {ok}/{len(MODELS)} 模型可用")
    sys.exit(0 if ok == len(MODELS) else 1)


if __name__ == "__main__":
    main()
