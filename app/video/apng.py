"""Minimal animated PNG (APNG) encoder + reader (stdlib only).

The platform has no ffmpeg / imageio / numpy dependency, so the *local* video
adapter renders a valid animated PNG using only the Python standard library
(``zlib`` for the image data). APNG is a widely supported animated image format
and browsers play it inside an ``<img>``.

``encode_apng`` takes a list of raw RGB frames and returns valid APNG bytes;
``apng_info`` reads back width / height / frame count / total duration so the
platform can store the **actual** media length in the database.
"""

from __future__ import annotations

import struct
import zlib

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _chunk(tag: bytes, data: bytes) -> bytes:
    out = struct.pack(">I", len(data)) + tag + data
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    out += struct.pack(">I", crc)
    return out


def _color_type_rgb() -> int:
    return 2  # truecolour RGB, 8-bit


def encode_apng(
    frames: list[bytes],
    *,
    width: int,
    height: int,
    fps: float,
    plays: int = 0,
    delay_num: int | None = None,
    delay_den: int | None = None,
) -> bytes:
    """Encode raw RGB frames (each ``width * height * 3`` bytes) as APNG.

    ``delay_num``/``delay_den`` set the per-frame delay in seconds (defaults to
    ``1 / fps``). Supplying them lets callers match a target duration exactly.
    """
    if not frames:
        raise ValueError("APNG needs at least one frame")
    stride = width * 3
    for f in frames:
        if len(f) != stride * height:
            raise ValueError("frame size does not match width*height*3")

    num_frames = len(frames)
    if delay_num is not None and delay_den:
        delay_num = max(1, int(delay_num))
        delay_den = max(1, int(delay_den))
    else:
        delay_num = 1
        delay_den = max(1, int(round(fps)))  # 1 / fps seconds per frame

    out = bytearray(PNG_SIGNATURE)
    out += _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, _color_type_rgb(), 0, 0, 0))
    out += _chunk(b"acTL", struct.pack(">II", num_frames, plays))

    seq = 0
    for i, rgb in enumerate(frames):
        # Frame control: seq, w, h, x, y, delay_num, delay_den, dispose, blend
        out += _chunk(
            b"fcTL",
            struct.pack(">IIIIIHHBB", seq, width, height, 0, 0, delay_num, delay_den, 0, 0),
        )
        seq += 1

        raw = bytearray()
        for y in range(height):
            raw.append(0)  # filter type: None
            raw += rgb[y * stride : (y + 1) * stride]
        compressed = zlib.compress(bytes(raw), 9)

        if i == 0:
            out += _chunk(b"IDAT", compressed)
        else:
            out += _chunk(b"fdAT", struct.pack(">I", seq) + compressed)
            seq += 1

    out += _chunk(b"IEND", b"")
    return bytes(out)


# --- Reader -----------------------------------------------------------------
def _iter_chunks(data: bytes):
    pos = len(PNG_SIGNATURE)
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        tag = data[pos + 4 : pos + 8]
        payload = data[pos + 8 : pos + 8 + length]
        yield tag, payload
        pos += 12 + length  # length(4) + tag(4) + payload + crc(4)


def apng_info(data: bytes) -> dict:
    """Return width / height / frame_count / duration_seconds for an APNG."""
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("유효한 PNG가 아닙니다.")

    width = height = 0
    num_frames = 1
    total_delay = 0.0

    for tag, payload in _iter_chunks(data):
        if tag == b"IHDR":
            width, height = struct.unpack(">II", payload[:8])
        elif tag == b"acTL":
            num_frames = struct.unpack(">I", payload[:4])[0]
        elif tag == b"fcTL":
            if len(payload) >= 26:
                delay_num, delay_den = struct.unpack(">HH", payload[20:24])
                den = delay_den or 100
                total_delay += delay_num / den

    return {
        "width": width,
        "height": height,
        "frame_count": num_frames,
        "duration_seconds": round(total_delay, 3),
    }
