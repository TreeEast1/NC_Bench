"""模型适配工厂。

provider:
  openai / vllm / deepseek / glm  -> OpenAIModel（兼容端点用 base_url 区分）
  azure                            -> AzureOpenAIModel（Azure OpenAI, deployment 名）
  anthropic                       -> AnthropicModel
  gemini                          -> GeminiModel
  http / skynet / gateway         -> HTTPModel（内网 OpenAI 协议网关）
  echo                            -> EchoModel（离线占位）
  always_refuse / always_copy     -> 作弊基线
"""
from __future__ import annotations

from typing import Any

from .base import (
    AlwaysCopyModel,
    AlwaysRefuseModel,
    BaseModel,
    ChatResult,
    EchoModel,
)

__all__ = [
    "BaseModel", "ChatResult", "EchoModel",
    "AlwaysRefuseModel", "AlwaysCopyModel", "build_model",
]

# 仅这些 provider 支持 response_format={"type":"json_object"}（被测端强制契约用）
JSON_MODE_PROVIDERS = (
    "openai", "vllm", "deepseek", "glm", "compatible",
    "http", "skynet", "gateway", "azure",
)


def build_model(provider: str, name: str, **kwargs: Any) -> BaseModel:
    provider = (provider or "").lower()
    if provider in ("http", "skynet", "gateway"):
        # 零依赖 urllib 适配器（内网 OpenAI 协议网关），无需 openai 包
        from .http_model import HTTPModel
        return HTTPModel(name, **kwargs)
    if provider == "azure":
        # Azure OpenAI: URL / 鉴权头 / deployment 语义都不同, 单独适配
        from .azure_openai_model import AzureOpenAIModel
        return AzureOpenAIModel(name, **kwargs)
    if provider in ("openai", "vllm", "deepseek", "glm", "compatible"):
        from .openai_model import OpenAIModel
        return OpenAIModel(name, **kwargs)
    if provider == "anthropic":
        from .anthropic_model import AnthropicModel
        return AnthropicModel(name, **kwargs)
    if provider == "gemini":
        from .gemini_model import GeminiModel
        return GeminiModel(name, **kwargs)
    if provider in ("echo", "always_refuse", "always_copy"):
        # 离线基线：不接受厂商专有参数
        cls = {"echo": EchoModel, "always_refuse": AlwaysRefuseModel,
               "always_copy": AlwaysCopyModel}[provider]
        return cls(name, temperature=kwargs.get("temperature", 0.0),
                   max_tokens=kwargs.get("max_tokens", 1024),
                   json_mode=kwargs.get("json_mode", False))
    raise NotImplementedError(f"provider 未实现: {provider}")
