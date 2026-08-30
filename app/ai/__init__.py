"""AI adapter package.

Provider integrations are built with an Adapter pattern. Every provider exposes
a common ``AIChatAdapter.generate()`` contract; the concrete adapter knows how to
translate that into the provider-specific request and normalize the response.

Use :func:`registry.get_adapter` to obtain an adapter for a provider.
"""
from .base import AIAdapter, AIAdapterError, AIChatMessage, AIResponse
from .registry import get_adapter, list_adapters, adapter_classes

__all__ = [
    "AIAdapter",
    "AIAdapterError",
    "AIChatMessage",
    "AIResponse",
    "get_adapter",
    "list_adapters",
    "adapter_classes",
]
