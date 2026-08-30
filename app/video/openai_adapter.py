"""OpenAI video adapter (Sora-style, OpenAI-compatible video endpoint).

POST ``{base_url}/videos/generations`` with ``{model, prompt, size, duration}``.
The response may carry the clip as a ``b64_json`` blob or a ``url``; we prefer
the inline blob and otherwise download from the URL. Duration falls back to the
requested scene duration when the provider does not return one.
"""

from __future__ import annotations

import base64

import requests

from .base import VideoAdapter, VideoAdapterError, VideoClip, VideoSettings


class OpenAIAdapter(VideoAdapter):
    provider_key = "openai"

    DEFAULT_BASE_URL = "https://api.openai.com/v1"

    def synthesize(
        self,
        prompt: str,
        *,
        settings: VideoSettings,
        duration_seconds: float = 0.0,
    ) -> VideoClip:
        settings = settings.normalized()
        if not settings.api_key:
            raise VideoAdapterError("OpenAI API 키가 설정되지 않았습니다.")
        prompt = (prompt or "").strip()
        if not prompt:
            raise VideoAdapterError("비디오 생성 프롬프트가 비어 있습니다.")

        model = settings.model or "sora-1"
        url = f"{self.base_url or self.DEFAULT_BASE_URL}/videos/generations"
        payload = {
            "model": model,
            "prompt": prompt,
            "size": settings.resolution,
            "duration": float(duration_seconds or 4.0) if duration_seconds else 4.0,
        }
        try:
            resp = requests.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {settings.api_key}"},
                timeout=600,
            )
        except requests.RequestException as exc:
            raise VideoAdapterError(f"OpenAI 비디오 요청 실패: {exc}") from exc

        if resp.status_code >= 400:
            raise VideoAdapterError(f"OpenAI 비디오 오류 {resp.status_code}: {resp.text[:200]}")

        try:
            data = resp.json()
        except ValueError as exc:
            raise VideoAdapterError("OpenAI 응답이 JSON이 아닙니다.") from exc

        item = _first_item(data)
        video_bytes = _extract_bytes(item)
        if not video_bytes:
            raise VideoAdapterError("OpenAI 응답에서 비디오 데이터를 찾을 수 없습니다.")

        duration = _extract_duration(item) or float(duration_seconds or 0.0)
        return VideoClip(
            video_bytes=video_bytes,
            duration_seconds=round(float(duration), 3),
            video_format="mp4",
            provider="openai",
            model=model,
            resolution=settings.resolution,
            fps=settings.fps,
            width=settings.width_height[0],
            height=settings.width_height[1],
            aspect_ratio=settings.aspect_ratio,
            prompt=prompt,
        )


def _first_item(data) -> dict:
    if isinstance(data, list):
        return data[0] if data else {}
    if isinstance(data, dict):
        if isinstance(data.get("data"), list) and data["data"]:
            return data["data"][0]
        return data
    return {}


def _extract_bytes(item: dict) -> bytes | None:
    b64 = item.get("b64_json") or item.get("video_b64")
    if b64:
        try:
            return base64.b64decode(b64)
        except (ValueError, TypeError) as exc:
            raise VideoAdapterError(f"OpenAI base64 데이터 오류: {exc}") from exc
    url = item.get("url") or item.get("video_url")
    if url:
        try:
            r = requests.get(url, timeout=120)
        except requests.RequestException as exc:
            raise VideoAdapterError(f"OpenAI 비디오 다운로드 실패: {exc}") from exc
        if r.status_code >= 400:
            raise VideoAdapterError(f"OpenAI 비디오 다운로드 오류 {r.status_code}")
        return r.content
    return None


def _extract_duration(item: dict):
    for key in ("duration", "duration_seconds", "seconds"):
        if item.get(key) is not None:
            try:
                return float(item[key])
            except (TypeError, ValueError):
                continue
    return None
