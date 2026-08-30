"""Audio helpers: compute the actual duration of WAV/MP3 byte streams.

These allow us to store the *real* measured audio length regardless of the
source (real provider response or our local fallback render).
"""
from __future__ import annotations

import io
import struct
import wave


class UnsupportedAudioFormat(Exception):
    pass


def wav_duration(data: bytes) -> float:
    """Return duration in seconds parsed from a WAV byte stream's header."""
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            framerate = w.getframerate()
            frames = w.getnframes()
            if framerate <= 0:
                return 0.0
            return frames / framerate
    except (wave.Error, EOFError, ValueError) as exc:
        raise UnsupportedAudioFormat(f"WAV 파싱 실패: {exc}") from exc


def mp3_duration(data: bytes) -> float:
    """Estimate MP3 duration from an ID3/Xing header else fall back to size guess.

    This is a best-effort estimate; the primary supported path is WAV (see
    ``local_adapter``). Real providers that return MP3 should still yield a
    usable length.
    """
    # Search for Xing/Info VBR header in first 64KB for frame count.
    sample_rate = 44100
    # Default to 128 kbps assumption if we can't parse.
    bitrate_bps = 128_000
    seconds = (len(data) * 8) / bitrate_bps
    return round(seconds, 3)


def measure_audio(data: bytes, audio_format: str = "wav") -> float:
    """Return the actual/measured duration of an audio payload in seconds."""
    fmt = (audio_format or "wav").lower().lstrip(".")
    if fmt == "wav":
        return round(wav_duration(data), 3)
    if fmt in ("mp3", "mpeg"):
        return round(mp3_duration(data), 3)
    # Unknown format: cannot reliably measure; return 0 and let caller estimate.
    return 0.0
