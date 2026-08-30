"""Adapter registry: map provider key -> adapter class.

Add a new provider by subclassing :class:`AIAdapter` and registering it here.
"""
from __future__ import annotations

from .anthropic_adapter import AnthropicAdapter
from .base import AIAdapter
from .custom_adapter import CustomAdapter
from .google_adapter import GoogleAdapter
from .openai_adapter import OpenAIAdapter

#: key -> adapter class
adapter_classes: dict[str, type[AIAdapter]] = {
    OpenAIAdapter.provider_key: OpenAIAdapter,
    GoogleAdapter.provider_key: GoogleAdapter,
    AnthropicAdapter.provider_key: AnthropicAdapter,
    CustomAdapter.provider_key: CustomAdapter,
}


def get_adapter(provider_key: str, *, api_key: str = "", base_url: str = "", default_model: str = "") -> AIAdapter:
    """Return an adapter instance for ``provider_key``.

    Raises ``KeyError`` for unknown providers.
    """
    try:
        cls = adapter_classes[provider_key]
    except KeyError as exc:
        raise ValueError(f"알 수 없는 AI Provider: {provider_key}") from exc
    return cls(api_key=api_key, base_url=base_url, default_model=default_model)


def list_adapters() -> list[str]:
    return list(adapter_classes.keys())
