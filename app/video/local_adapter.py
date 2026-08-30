"""Local video adapter (deterministic fallback).

When no real video provider is configured, the platform renders a valid
animated PNG whose length matches the scene's target duration (accounting for
the configured FPS). The produced clip is a moving colour-band animation that is
deterministic for a given prompt, so the measured duration is real and the bytes
can be served back without external credentials.

This uses only the Python standard library (``app.video.apng``).
"""

from __future__ import annotations

import hashlib

from .apng import apng_info, encode_apng
from .base import (
    LOCAL_MAX_SIDE,
    VideoAdapter,
    VideoClip,
    VideoSettings,
    normalize_resolution,
)

# Bounds for the deterministic placeholder animation.
MIN_FRAMES = 2
MAX_FRAMES = 60


def _hsv_to_rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
    """Convert HSV (h in [0,360), s/v in [0,1]) to 8-bit RGB."""
    c = v * s
    x = c * (1 - abs((h / 60.0) % 2 - 1))
    m = v - c
    if h < 60:
        r, g, b = c, x, 0.0
    elif h < 120:
        r, g, b = x, c, 0.0
    elif h < 180:
        r, g, b = 0.0, c, x
    elif h < 240:
        r, g, b = 0.0, x, c
    elif h < 300:
        r, g, b = x, 0.0, c
    else:
        r, g, b = c, 0.0, x
    return (
        int(round((r + m) * 255)),
        int(round((g + m) * 255)),
        int(round((b + m) * 255)),
    )


def _base_hue(prompt: str) -> float:
    digest = hashlib.sha256((prompt or "").encode("utf-8")).hexdigest()
    return int(digest[:6], 16) % 360


def _fit_render_size(resolution: str) -> tuple[int, int]:
    """Fit the requested WxH into a small render canvas (preserving aspect)."""
    res = normalize_resolution(resolution)
    if not res:
        return 64, 36
    w, _, h = res.partition("x")
    w, h = int(w), int(h)
    long_side = max(w, h)
    if long_side <= 0:
        return 64, 36
    scale = LOCAL_MAX_SIDE / long_side
    rw = max(8, int(round(w * scale)))
    rh = max(8, int(round(h * scale)))
    return rw, rh


def _render_frame(rgb: bytearray, rw: int, rh: int, frame: int, total: int, base_hue: float):
    """Fill ``rgb`` with horizontal colour bands that shift over frames."""
    for y in range(rh):
        hue = (base_hue + (frame * 360.0 / total) + (y * 120.0 / rh)) % 360
        r, g, b = _hsv_to_rgb(hue, 0.6, 0.9)
        for x in range(rw):
            off = (y * rw + x) * 3
            rgb[off] = r
            rgb[off + 1] = g
            rgb[off + 2] = b


class LocalAdapter(VideoAdapter):
    provider_key = "local"

    def synthesize(
        self,
        prompt: str,
        *,
        settings: VideoSettings,
        duration_seconds: float = 0.0,
    ) -> VideoClip:
        settings = settings.normalized()
        if not settings.provider:
            settings.provider = "local"

        target = float(duration_seconds or 3.0)
        if target <= 0:
            target = 3.0
        fps = settings.fps

        # Keep the file small by capping frames, but honour the target duration:
        # render at ``render_fps`` frames so the per-frame delay yields ``target``.
        render_fps = min(fps, MAX_FRAMES / max(target, 0.5))
        frames = max(MIN_FRAMES, min(MAX_FRAMES, int(round(target * render_fps))))
        delay_num, delay_den = _delay_fraction(target, frames)

        rw, rh = _fit_render_size(settings.resolution)
        base_hue = _base_hue(prompt)

        frame_data = []
        for i in range(frames):
            buf = bytearray(rw * rh * 3)
            _render_frame(buf, rw, rh, i, frames, base_hue)
            frame_data.append(bytes(buf))

        apng_bytes = encode_apng(
            frame_data, width=rw, height=rh, fps=render_fps,
            delay_num=delay_num, delay_den=delay_den,
        )
        info = apng_info(apng_bytes)
        measured = info.get("duration_seconds") or 0.0

        return VideoClip(
            video_bytes=apng_bytes,
            duration_seconds=round(measured, 3),
            video_format="apng",
            provider="local",
            model="local",
            resolution=settings.resolution,
            fps=settings.fps,
            width=rw,
            height=rh,
            aspect_ratio=settings.aspect_ratio,
            prompt=(prompt or ""),
            meta={
                "frame_count": info.get("frame_count", frames),
                "render_fps": round(render_fps, 3),
                "target_seconds": round(target, 3),
            },
        )


def _delay_fraction(target: float, frames: int) -> tuple[int, int]:
    """Return (num, den) for a per-frame delay of ``target / frames`` seconds.

    Uses a reduced exact rational so the sum of frame delays matches the target
    duration (den <= 65535, the APNG delay field limit).
    """
    from fractions import Fraction

    delay = Fraction(int(round(target * 10000)), frames * 10000)
    num, den = delay.numerator, delay.denominator
    # Clamp to a 16-bit denominator if the reduced value is somehow too big.
    while den > 65535:
        num = (num // 2) or 1
        den = (den // 2) or 1
    return max(1, num), max(1, den)
