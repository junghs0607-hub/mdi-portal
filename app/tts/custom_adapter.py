"""Custom TTS adapter (OpenAI-compatible /v1/audio/speech on a custom base_url).

Lets the platform talk to self-hosted or custom OpenAI-compatible speech
services.
"""
from __future__ import annotations

import requests

from .audio import measure_audio
from .base import TTSAdapter, TTSAdapterError, TTSAudio, TTSSettings


class CustomAdapter(TTSAdapter):
    provider_key = "custom"

    def synthesize(self, text: str, *, settings: TTSSettings) -> TTSAudio:
        settings = settings.normalized()
        if not self.base_url:
            raise TTSAdapterError("Custom TTS 서비스 base_url이 설정되지 않았습니다.")

        url = f"{self.base_url}/audio/speech"
        payload = {
            "model": settings.model or "tts-1",
            "voice": self.resolve_voice(settings.voice),
            "input": text,
            "response_format": "wav",
            "speed": settings.speed,
        }
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=60)
        except requests.RequestException as exc:
            raise TTSAdapterError(f"Custom TTS 요청 실패: {exc}") from exc

        if resp.status_code >= 400:
            raise TTSAdapterError(f"Custom TTS 오류 {resp.status_code}: {resp.text[:200]}")

        audio = resp.content
        duration = measure_audio(audio, "wav")
        return TTSAudio(
            audio_bytes=audio,
            duration_seconds=duration,
            audio_format="wav",
            provider="custom",
            model=payload["model"],
            voice=payload["voice"],
        )
