"""Local TTS adapter (deterministic fallback).

When no real TTS provider is configured, the platform renders a silenced WAV
whose length corresponds to the estimated narration time (accounting for speed).
This produces a real, measurable audio file so the "actual audio length" can be
stored and served without external credentials.
"""
from __future__ import annotations

import math
import struct
import wave
import io

from .base import TTSAdapter, TTSAdapterError, TTSAudio, TTSSettings

DEFAULT_SAMPLE_RATE = 24000
DEFAULT_CHANNELS = 1
DEFAULT_SAMPLE_WIDTH = 2  # 16-bit

# Local fallback speech rate (syllables/sec) at speed=1.0.
LOCAL_RATE_SYLLABLES_PER_SEC = 3.6


def _estimate_syllables(text: str) -> int:
    total = 0
    for ch in text:
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:  # Hangul syllable
            total += 1
        elif not ch.isspace():
            total += 1
    return total


class LocalAdapter(TTSAdapter):
    provider_key = "local"

    def synthesize(self, text: str, *, settings: TTSSettings) -> TTSAudio:
        settings = settings.normalized()
        if not text:
            raise TTSAdapterError("합성할 텍스트가 비어 있습니다.")

        syllables = _estimate_syllables(text)
        # Higher speech speed shortens the duration; pitch does not change time.
        speed = max(settings.speed, 0.25)
        total_syllables = syllables * (1.0 / speed)
        estimated_seconds = total_syllables / LOCAL_RATE_SYLLABLES_PER_SEC

        # Pad a little so it reads naturally; target at least 0.6s.
        seconds = max(round(estimated_seconds, 3), 0.6)

        # Pitch shifts the effective sample rate (kept subtle, within a sane band)
        # so it has a measurable effect without distorting the length heavily.
        pitch = min(max(settings.pitch, 0.5), 2.0)
        sample_rate = int(DEFAULT_SAMPLE_RATE * pitch)
        frames = int(seconds * sample_rate)

        wav_bytes = _build_silence_wav(sample_rate, frames)

        # Measure the REAL duration from the generated WAV header.
        actual = _wav_duration(wav_bytes)

        return TTSAudio(
            audio_bytes=wav_bytes,
            duration_seconds=round(actual, 3),
            audio_format="wav",
            provider="local",
            model="local",
            voice=settings.voice or "default",
            meta={"sample_rate": sample_rate, "channels": DEFAULT_CHANNELS,
                  "estimated_seconds": round(estimated_seconds, 3)},
        )


def _build_silence_wav(sample_rate: int, frames: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(DEFAULT_CHANNELS)
        w.setsampwidth(DEFAULT_SAMPLE_WIDTH)
        w.setframerate(sample_rate)
        # Write near-zero (silence) audio to keep size small but valid.
        n = frames * DEFAULT_CHANNELS
        # Use signed 16-bit silence (0) padded with zeros.
        w.writeframes(b"\x00\x00" * n)
    return buf.getvalue()


def _wav_duration(data: bytes) -> float:
    with wave.open(io.BytesIO(data), "rb") as w:
        r = w.getframerate()
        f = w.getnframes()
        return (f / r) if r else 0.0
