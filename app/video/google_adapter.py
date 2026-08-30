"""Google video adapter (Veo-style, generative-video API).

POST ``{base_url}/videos:generateContent`` with ``{model, prompt, ...}``.
The payload shape differs from OpenAI's, so it has its own body; the response
handling (``b64_json`` / ``url``) is shared with the OpenAI adapter.
"""

from __future__ import annotations

import requests

from .base import VideoAdapter, VideoAdapterError, VideoClip, VideoSettings
from .openai_adapter import _extract_bytes, _extract_duration, _first_item


class GoogleAdapter(VideoAdapter):
    provider_key = "google"

    DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def synthesize(
        self,
        prompt: str,
        *,
        settings: VideoSettings,
        duration_seconds: float = 0.0,
    ) -> VideoClip:
        settings = settings.normalized()
        if not settings.api_key:
            raise VideoAdapterError("Google API 키가 설정되지 않았습니다.")
        prompt = (prompt or "").strip()
        if not prompt:
            raise VideoAdapterError("비디오 생성 프롬프트가 비어 있습니다.")

        model = settings.model or "gemini-2.0-flash-exp"
        url = f"{self.base_url or self.DEFAULT_BASE_URL}/videos:generateContent"
        payload = {
            "model": f"models/{model}",
            "prompt": prompt,
            "image_config": {"aspect_ratio": settings.aspect_ratio},
        }
        try:
            resp = requests.post(
                url,
                json=payload,
                params={"key": settings.api_key},
                timeout=600,
            )
        except requests.RequestException as exc:
            raise VideoAdapterError(f"Google 비디오 요청 실패: {exc}") from exc

        if resp.status_code >= 400:
            raise VideoAdapterError(f"Google 비디오 오류 {resp.status_code}: {resp.text[:200]}")

        try:
            data = resp.json()
        except ValueError as exc:
            raise VideoAdapterError("Google 응답이 JSON이 아닙니다.") from exc

        item = _first_item(data)
        video_bytes = _extract_bytes(item)
        if not video_bytes:
            raise VideoAdapterError("Google 응답에서 비디오 데이터를 찾을 수 없습니다.")

        duration = _extract_duration(item) or float(duration_seconds or 0.0)
        return VideoClip(
            video_bytes=video_bytes,
            duration_seconds=round(float(duration), 3),
            video_format="mp4",
            provider="google",
            model=model,
            resolution=settings.resolution,
            fps=settings.fps,
            width=settings.width_height[0],
            height=settings.width_height[1],
            aspect_ratio=settings.aspect_ratio,
            prompt=prompt,
        )
