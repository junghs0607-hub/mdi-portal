"""Google Gemini adapter (generateContent)."""
from __future__ import annotations

import requests

from .base import AIAdapter, AIAdapterError, AIChatMessage, AIResponse


class GoogleAdapter(AIAdapter):
    provider_key = "google"

    DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def generate(self, messages, *, model=None, temperature=0.7, max_tokens=None, **kwargs):
        model_name = self.resolve_model(model)
        if not self.api_key:
            raise AIAdapterError("Google API 키가 설정되지 않았습니다.")
        if not model_name:
            raise AIAdapterError("모델이 지정되지 않았습니다.")

        url = (
            f"{self.base_url or self.DEFAULT_BASE_URL}"
            f"/models/{model_name}:generateContent"
            f"?key={self.api_key}"
        )
        contents = []
        for m in messages:
            role = "model" if m.role == "assistant" else ("user" if m.role == "user" else "user")
            contents.append({"role": role, "parts": [{"text": m.content}]})

        payload = {"contents": contents, "generationConfig": {"temperature": temperature}}
        if max_tokens is not None:
            payload["generationConfig"]["maxOutputTokens"] = max_tokens

        try:
            resp = requests.post(url, json=payload, timeout=60)
        except requests.RequestException as exc:
            raise AIAdapterError(f"Google 요청 실패: {exc}") from exc

        if resp.status_code >= 400:
            raise AIAdapterError(f"Google 오류 {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError, TypeError) as exc:
            raise AIAdapterError(f"Google 응답 형식 오류: {data}") from exc

        return AIResponse(
            text=text,
            provider=self.provider_key,
            model=model_name,
            usage={"prompt_tokens": data.get("usageMetadata", {}).get("promptTokenCount")},
        )
