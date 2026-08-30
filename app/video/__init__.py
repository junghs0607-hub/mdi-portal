"""Video adapter package (STEP 8).

Video generation integrations use the same Adapter pattern as the AI chat and
TTS layers. Providers expose a common :meth:`synthesize` contract returning
:class:`VideoClip` (bytes + measured metadata). Use
:func:`registry.get_video_adapter` to obtain one.
"""

from .base import (
    ASPECT_RATIO_CHOICES,
    DEFAULT_ASPECT_RATIO,
    DEFAULT_FPS,
    DEFAULT_RESOLUTION,
    VideoAdapter,
    VideoAdapterError,
    VideoClip,
    VideoSettings,
    normalize_resolution,
    resolution_to_wh,
)
from .registry import (
    get_video_adapter,
    list_video_adapters,
    video_adapter_classes,
)
from .local_adapter import LocalAdapter

__all__ = [
    "ASPECT_RATIO_CHOICES",
    "DEFAULT_ASPECT_RATIO",
    "DEFAULT_FPS",
    "DEFAULT_RESOLUTION",
    "VideoAdapter",
    "VideoAdapterError",
    "VideoClip",
    "VideoSettings",
    "normalize_resolution",
    "resolution_to_wh",
    "get_video_adapter",
    "list_video_adapters",
    "video_adapter_classes",
    "LocalAdapter",
]
