"""OpenAI TTS adapter (Audio → /v1/audio/speech)."""
from __future__ import annotations

import requests

from .audio import measure_audio
from .base import TTSAdapter, TTSAdapterError, TTSAudio, TTSSettings

# OpenAI supports a fixed set of voices.
OPENAI_VOICES = ("alloy", "echo", "fable", "onyx", "nova", "shimmer")


class OpenAIAdapter(TTSAdapter):
    provider_key = "openai"

    DEFAULT_BASE_URL = "https://api.openai.com/v1"

    def synthesize(self, text: str, *, settings: TTSSettings) -> TTSAudio:
        settings = settings.normalized()
        if not self.api_key:
            raise TTSAdapterError("OpenAI API 키가 설정되지 않았습니다.")
        voice = self.resolve_voice(settings.voice)
        if voice not in OPENAI_VOICES:
            voice = "nova"
        model = settings.model or ("tts-1-hd" if settings.speed > 1.0 else "tts-1")

        url = f"{self.base_url or self.DEFAULT_BASE_URL}/audio/speech"
        payload = {
            "model": model,
            "voice": voice,
            "input": text,
            "response_format": "wav",
            "speed": settings.speed,
        }
        try:
            resp = requests.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=60,
            )
        except requests.RequestException as exc:
            raise TTSAdapterError(f"OpenAI TTS 요청 실패: {exc}") from exc

        if resp.status_code >= 400:
            raise TTSAdapterError(f"OpenAI TTS 오류 {resp.status_code}: {resp.text[:200]}")

        audio = resp.content
        duration = measure_audio(audio, "wav")
        return TTSAudio(
            audio_bytes=audio,
            duration_seconds=duration,
            audio_format="wav",
            provider="openai",
            model=model,
            voice=voice,
        )
