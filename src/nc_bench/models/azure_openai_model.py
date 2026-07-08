"""Azure OpenAI 适配器。

Azure 与公网 OpenAI 的差异（本文件的存在理由）：
  1. URL 结构:  /openai/deployments/{deployment}/chat/completions?api-version=...
  2. 鉴权头:    api-key: <key>   （不是 Authorization: Bearer）
  3. 模型名传的是 "deployment 名"（本仓库里等价于 config.model.name），
     不是 actual model snapshot 名（那个只在计费和日志里出现）。

因此不能复用 OpenAIModel（会 404）也不能直接复用 HTTPModel（拼错 URL、鉴权头错）。
本类既支持官方 openai SDK 的 AzureOpenAI 客户端（首选），也支持 httpx 直连兜底。

用法（configs 里）：
    model / judge:
      provider: azure
      name: gpt-4o-mini            # ← Azure deployment 名
      base_url: https://<res>.openai.azure.com
      api_version: 2024-02-15-preview

环境变量（任一即可）：AZURE_OPENAI_API_KEY / OPENAI_API_KEY / NCBENCH_API_KEY
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any

from .base import BaseModel, ChatResult

_DEFAULT_API_VERSION = "2024-02-15-preview"


class AzureOpenAIModel(BaseModel):
    def __init__(
        self,
        name: str,
        base_url: str | None = None,
        api_version: str | None = None,
        api_key: str | None = None,
        api_key_env: str = "AZURE_OPENAI_API_KEY",
        **kwargs: Any,
    ) -> None:
        super().__init__(name, **kwargs)
        if not base_url:
            base_url = os.environ.get("AZURE_OPENAI_ENDPOINT")
        if not base_url:
            raise ValueError(
                "AzureOpenAIModel 需要 base_url（例如 https://<res>.openai.azure.com）")
        self.endpoint_base = base_url.rstrip("/")
        self.api_version = api_version or os.environ.get(
            "AZURE_OPENAI_API_VERSION", _DEFAULT_API_VERSION)
        self.api_key = (
            api_key
            or os.environ.get(api_key_env)
            or os.environ.get("OPENAI_API_KEY")
            or os.environ.get("NCBENCH_API_KEY")
            or ""
        )
        self._local = threading.local()          # 每线程独立 SDK client 或 httpx client
        self._use_sdk = self._try_init_sdk()

    # ---- 首选：官方 azure-openai SDK ----
    def _try_init_sdk(self) -> bool:
        try:
            from openai import AzureOpenAI  # noqa: F401
            return True
        except ImportError:
            return False

    def _sdk_client(self):
        c = getattr(self._local, "sdk", None)
        if c is not None:
            return c
        from openai import AzureOpenAI
        c = AzureOpenAI(
            azure_endpoint=self.endpoint_base,
            api_key=self.api_key,
            api_version=self.api_version,
            timeout=self.timeout,
        )
        self._local.sdk = c
        return c

    # ---- 兜底：httpx 直连 ----
    def _httpx_client(self):
        try:
            import httpx
        except ImportError:
            return None
        c = getattr(self._local, "httpx", None)
        if c is None:
            c = httpx.Client(timeout=self.timeout)
            self._local.httpx = c
        return c

    def _httpx_endpoint(self) -> str:
        # deployment 名 = self.name
        return (f"{self.endpoint_base}/openai/deployments/{self.name}"
                f"/chat/completions?api-version={self.api_version}")

    def _payload(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        p: dict[str, Any] = {
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if self.json_mode:
            p["response_format"] = {"type": "json_object"}
        return p

    def _chat_once(self, messages: list[dict[str, str]]) -> ChatResult:
        if self._use_sdk:
            kw: dict[str, Any] = dict(
                model=self.name,                 # deployment 名
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
            if self.json_mode:
                kw["response_format"] = {"type": "json_object"}
            resp = self._sdk_client().chat.completions.create(**kw)
            text = resp.choices[0].message.content or ""
            usage = getattr(resp, "usage", None)
            return ChatResult(
                text=text,
                in_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                out_tokens=getattr(usage, "completion_tokens", 0) or 0,
            )
        # ---- httpx 兜底 ----
        cli = self._httpx_client()
        if cli is None:
            raise RuntimeError(
                "AzureOpenAIModel 需要 openai>=1.0 或 httpx 之一；两者均未安装")
        resp = cli.post(
            self._httpx_endpoint(),
            headers={"api-key": self.api_key, "Content-Type": "application/json"},
            json=self._payload(messages),
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Azure HTTP {resp.status_code}: {resp.text[:300]}")
        body = resp.json()
        if "error" in body:
            raise RuntimeError(f"Azure API error: {body['error']}")
        text = body["choices"][0]["message"].get("content") or ""
        usage = body.get("usage", {}) or {}
        return ChatResult(
            text=text,
            in_tokens=usage.get("prompt_tokens", 0) or 0,
            out_tokens=usage.get("completion_tokens", 0) or 0,
        )
