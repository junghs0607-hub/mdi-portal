"""TTS adapter package.

Text-to-speech integrations use the same Adapter pattern as the AI chat layer.
Providers expose a common :meth:`synthesize` contract returning :class:`TTSAudio`
(bytes + actual duration). Use :func:`registry.get_tts_adapter` to obtain one.
"""
from .base import (
    TTSAdapter,
    TTSAdapterError,
    TTSSettings,
    TTSAudio,
)
from .registry import (
    get_tts_adapter,
    list_tts_adapters,
    tts_adapter_classes,
)
from .local_adapter import LocalAdapter

__all__ = [
    "TTSAdapter",
    "TTSAdapterError",
    "TTSSettings",
    "TTSAudio",
    "get_tts_adapter",
    "list_tts_adapters",
    "tts_adapter_classes",
    "LocalAdapter",
]
