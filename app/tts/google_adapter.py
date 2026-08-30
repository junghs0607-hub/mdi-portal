"""Google Cloud TTS adapter (Text-to-Speech /v1)."""
from __future__ import annotations

import requests

from .audio import measure_audio
from .base import TTSAdapter, TTSAdapterError, TTSAudio, TTSSettings


class GoogleAdapter(TTSAdapter):
    provider_key = "google"

    DEFAULT_BASE_URL = "https://texttospeech.googleapis.com/v1"

    # Map a friendly language code to a Google TTS voice name.
    # Add more as needed; default to a Korean voice.
    def _voice_name(self, settings: TTSSettings) -> str:
        if settings.voice:
            return settings.voice
        lang = (settings.language or "ko").lower()
        return {
            "ko": "ko-KR-Neural2-A",
            "en": "en-US-Neural2-F",
            "ja": "ja-JP-Neural2-B",
            "zh": "cmn-CN-Wavenet-A",
        }.get(lang, "ko-KR-Neural2-A")

    def synthesize(self, text: str, *, settings: TTSSettings) -> TTSAudio:
        settings = settings.normalized()
        if not self.api_key:
            raise TTSAdapterError("Google API 키가 설정되지 않았습니다.")

        voice = self._voice_name(settings)
        url = f"{self.base_url or self.DEFAULT_BASE_URL}/text:synthesize?key={self.api_key}"
        payload = {
            "input": {"text": text},
            "voice": {"languageCode": settings.language or "ko-KR", "name": voice},
            "audioConfig": {
                "audioEncoding": "LINEAR16",
                "speakingRate": settings.speed,
                "pitch": (settings.pitch - 1.0) * 10.0,
            },
        }
        try:
            resp = requests.post(url, json=payload, timeout=60)
        except requests.RequestException as exc:
            raise TTSAdapterError(f"Google TTS 요청 실패: {exc}") from exc

        if resp.status_code >= 400:
            raise TTSAdapterError(f"Google TTS 오류 {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        import base64
        audio = base64.b64decode(data.get("audioContent", ""))
        duration = measure_audio(audio, "wav")
        return TTSAudio(
            audio_bytes=audio,
            duration_seconds=duration,
            audio_format="wav",
            provider="google",
            model=voice,
            voice=voice,
        )
