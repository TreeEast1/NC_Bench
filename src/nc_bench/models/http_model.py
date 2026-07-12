"""HTTP 适配器，走 OpenAI 协议的 /chat/completions。

优先用 httpx（连接池, 真并发友好）；无 httpx 时回退到标准库 urllib。
并发要点：每线程独立 httpx.Client（threading.local），避免跨线程锁竞争，
使多对话并发时真正并行（urllib 版在多线程下并发度会严重退化）。

base_url 约定：/chat/completions 之前的前缀。
  例: https://api.deepseek.com  ->  POST {base_url}/chat/completions
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any

from .base import BaseModel, ChatResult

try:
    import httpx
    _HAS_HTTPX = True
except ImportError:
    _HAS_HTTPX = False


class HTTPModel(BaseModel):
    def __init__(self, name: str, base_url: str,
                 api_key: str | None = None,
                 api_key_env: str = "NCBENCH_API_KEY",
                 send_response_format: bool = True,
                 rate_limit_rpm: float = 0,
                 **kwargs: Any) -> None:
        super().__init__(name, **kwargs)
        if not base_url:
            raise ValueError("HTTPModel 需要 base_url")
        self.endpoint = base_url.rstrip("/") + "/chat/completions"
        self.api_key = api_key or os.environ.get(api_key_env) or os.environ.get("NCBENCH_API_KEY", "")
        self.send_response_format = send_response_format
        self._local = threading.local()          # 每线程独立 client
        # 限速器: rate_limit_rpm > 0 时, 多线程共享一个锁+时间戳, 确保请求间隔
        self._rate_limit_rpm = rate_limit_rpm
        self._rate_lock = threading.Lock()
        self._last_req_time = 0.0

    # ---- 每线程独立 httpx client ----
    def _client(self):
        if not _HAS_HTTPX:
            return None
        c = getattr(self._local, "client", None)
        if c is None:
            c = httpx.Client(timeout=self.timeout)
            self._local.client = c
        return c

    def _payload(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.name,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if self.json_mode and self.send_response_format:
            payload["response_format"] = {"type": "json_object"}
        return payload

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _parse_body(self, body: dict[str, Any]) -> ChatResult:
        if "error" in body:
            raise RuntimeError(f"API error: {body['error']}")
        text = body["choices"][0]["message"].get("content") or ""
        usage = body.get("usage", {}) or {}
        return ChatResult(
            text=text,
            in_tokens=usage.get("prompt_tokens", 0) or 0,
            out_tokens=usage.get("completion_tokens", 0) or 0,
        )

    def _throttle(self) -> None:
        """限速: 多线程共享, 确保两次请求间隔 >= 60/rpm 秒。"""
        if self._rate_limit_rpm <= 0:
            return
        import time as _time
        min_interval = 60.0 / self._rate_limit_rpm
        with self._rate_lock:
            now = _time.monotonic()
            elapsed = now - self._last_req_time
            if elapsed < min_interval:
                _time.sleep(min_interval - elapsed)
            self._last_req_time = _time.monotonic()

    def _chat_once(self, messages: list[dict[str, str]]) -> ChatResult:
        self._throttle()  # 限速: 确保请求间隔满足 RPM 限制
        payload = self._payload(messages)
        if _HAS_HTTPX:
            resp = self._client().post(self.endpoint, headers=self._headers(), json=payload)
            if resp.status_code != 200:
                raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
            return self._parse_body(resp.json())
        # ---- urllib 回退 ----
        import urllib.error
        import urllib.request
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(self.endpoint, data=data, method="POST",
                                     headers=self._headers())
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return self._parse_body(json.loads(r.read().decode("utf-8")))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "ignore")[:300]
            raise RuntimeError(f"HTTP {e.code}: {detail}") from e
