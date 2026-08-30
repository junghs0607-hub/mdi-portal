"""Video adapter interface + shared value objects (STEP 8).

A video provider turns a Scene's structured prompt into an actual video clip.
Every provider subclasses :class:`VideoAdapter` and implements :meth:`synthesize`.
The registry (``app/video/registry.py``) maps a provider key to its adapter class.

Settings (STEP 8):
    provider / model / api_url / api_key / resolution / fps / aspect_ratio
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

# Allowed aspect ratios (matches project-level defaults).
ASPECT_RATIO_CHOICES = ("9:16", "16:9", "1:1", "4:5", "5:4", "4:3", "3:4", "21:9")
DEFAULT_ASPECT_RATIO = "9:16"
DEFAULT_RESOLUTION = "1920x1080"
DEFAULT_FPS = 30.0

# Placeholder render cap for the local adapter (keeps files small).
LOCAL_MAX_SIDE = 96


class VideoAdapterError(Exception):
    """Raised when a video adapter cannot produce a clip."""


@dataclass
class VideoSettings:
    """The seven video settings: Provider / Model / API URL / API Key / Resolution / FPS / Aspect Ratio."""

    provider: str = "local"
    model: str = ""
    api_url: str = ""
    api_key: str = ""
    resolution: str = DEFAULT_RESOLUTION
    fps: float = DEFAULT_FPS
    aspect_ratio: str = DEFAULT_ASPECT_RATIO

    def normalized(self) -> "VideoSettings":
        self.provider = (self.provider or "local").lower()
        self.resolution = normalize_resolution(self.resolution) or DEFAULT_RESOLUTION
        try:
            self.fps = min(max(float(self.fps or DEFAULT_FPS), 1.0), 60.0)
        except (TypeError, ValueError):
            self.fps = DEFAULT_FPS
        self.aspect_ratio = self.aspect_ratio or DEFAULT_ASPECT_RATIO
        return self

    @property
    def width_height(self) -> tuple[int, int]:
        return resolution_to_wh(self.resolution)


def normalize_resolution(resolution) -> str:
    """Return ``WxH`` used by the API, or ``""`` if not a valid WxH string."""
    if not resolution:
        return ""
    if "x" not in str(resolution):
        return ""
    w, _, h = str(resolution).partition("x")
    try:
        w = int(w)
        h = int(h)
    except (TypeError, ValueError):
        return ""
    if w <= 0 or h <= 0 or w > 16384 or h > 16384:
        return ""
    return f"{w}x{h}"


def resolution_to_wh(resolution) -> tuple[int, int]:
    res = normalize_resolution(resolution)
    if not res:
        return 1920, 1080
    w, _, h = res.partition("x")
    return int(w), int(h)


@dataclass
class VideoClip:
    """The result of a generation: raw video bytes + measured metadata."""

    video_bytes: bytes
    duration_seconds: float
    video_format: str = "mp4"  # mp4 / apng / gif...
    provider: str = ""
    model: str = ""
    resolution: str = ""
    fps: float = 0.0
    width: int = 0
    height: int = 0
    aspect_ratio: str = DEFAULT_ASPECT_RATIO
    prompt: str = ""
    meta: dict = field(default_factory=dict)


class VideoAdapter(ABC):
    """Base class for video provider adapters."""

    provider_key: str = ""

    def __init__(self, *, api_key: str = "", base_url: str = ""):
        self.api_key = api_key or ""
        self.base_url = (base_url or "").rstrip("/")

    @abstractmethod
    def synthesize(
        self,
        prompt: str,
        *,
        settings: VideoSettings,
        duration_seconds: float = 0.0,
    ) -> VideoClip:
        """Generate a video from ``prompt`` and return :class:`VideoClip`.

        Implementations must raise :class:`VideoAdapterError` on failure and set
        ``duration_seconds`` to the *actual* length of the produced clip.
        """
        raise NotImplementedError

    def test_connection(self) -> VideoClip:
        """Lightweight smoke test used by the settings UI."""
        return self.synthesize(
            "test clip",
            settings=VideoSettings(provider=self.provider_key or "local"),
            duration_seconds=2.0,
        )

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<{type(self).__name__} key={self.provider_key!r}>"
