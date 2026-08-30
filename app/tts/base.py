"""TTS adapter interface + shared value objects.

Every TTS provider subclasses :class:`TTSAdapter` and implements :meth:`synthesize`.
The registry (``app/tts/registry.py``) maps a provider key to its adapter class.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class TTSAdapterError(Exception):
    """Raised when a TTS adapter cannot complete a synthesis."""


@dataclass
class TTSSettings:
    """The six TTS settings: Provider / Model / Voice / Language / Speed / Pitch."""

    provider: str = "local"
    model: str = ""
    voice: str = ""
    language: str = "ko"
    speed: float = 1.0
    pitch: float = 1.0

    def normalized(self) -> "TTSSettings":
        self.speed = min(max(float(self.speed or 1.0), 0.25), 3.0)
        self.pitch = min(max(float(self.pitch or 1.0), 0.25), 3.0)
        return self


@dataclass
class TTSAudio:
    """The result of a synthesis: raw audio bytes + measured duration."""

    audio_bytes: bytes
    duration_seconds: float
    audio_format: str = "wav"
    provider: str = ""
    model: str = ""
    voice: str = ""
    #: extra metadata (e.g. sample_rate, channels)
    meta: dict = field(default_factory=dict)


class TTSAdapter(ABC):
    """Base class for TTS provider adapters."""

    provider_key: str = ""

    def __init__(self, *, api_key: str = "", base_url: str = "", default_voice: str = ""):
        self.api_key = api_key or ""
        self.base_url = (base_url or "").rstrip("/")
        self.default_voice = default_voice or ""

    def resolve_voice(self, voice: str) -> str:
        return voice or self.default_voice or "default"

    @abstractmethod
    def synthesize(
        self,
        text: str,
        *,
        settings: TTSSettings,
    ) -> TTSAudio:
        """Synthesize speech from ``text`` and return :class:`TTSAudio`.

        Implementations must raise :class:`TTSAdapterError` on failure and should
        set ``duration_seconds`` to the *actual* length of the produced audio.
        """
        raise NotImplementedError

    def test_connection(self) -> TTSAudio:
        """Lightweight smoke test used by the settings UI."""
        return self.synthesize("ping", settings=TTSSettings(provider=self.provider_key or "local"))

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<{type(self).__name__} key={self.provider_key!r}>"
