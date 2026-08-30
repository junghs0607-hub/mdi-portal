"""Video adapter registry: map provider key -> adapter class.

``local`` is always available and is the deterministic fallback when no external
video provider is configured.
"""

from __future__ import annotations

from .base import VideoAdapter
from .custom_adapter import CustomAdapter
from .google_adapter import GoogleAdapter
from .local_adapter import LocalAdapter
from .openai_adapter import OpenAIAdapter

#: key -> adapter class
video_adapter_classes: dict[str, type[VideoAdapter]] = {
    LocalAdapter.provider_key: LocalAdapter,
    OpenAIAdapter.provider_key: OpenAIAdapter,
    GoogleAdapter.provider_key: GoogleAdapter,
    CustomAdapter.provider_key: CustomAdapter,
}


def get_video_adapter(
    provider_key: str,
    *,
    api_key: str = "",
    base_url: str = "",
) -> VideoAdapter:
    """Return a video adapter instance for ``provider_key``."""
    if not provider_key:
        provider_key = "local"
    try:
        cls = video_adapter_classes[provider_key]
    except KeyError as exc:
        raise ValueError(f"알 수 없는 Video Provider: {provider_key}") from exc
    return cls(api_key=api_key, base_url=base_url)


def list_video_adapters() -> list[str]:
    return list(video_adapter_classes.keys())
