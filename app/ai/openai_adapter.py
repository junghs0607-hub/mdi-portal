"""OpenAI adapter (OpenAI-compatible /chat/completions)."""
from __future__ import annotations

import requests

from .base import AIAdapter, AIAdapterError, AIChatMessage, AIResponse


class OpenAIAdapter(AIAdapter):
    provider_key = "openai"

    DEFAULT_BASE_URL = "https://api.openai.com/v1"

    def generate(self, messages, *, model=None, temperature=0.7, max_tokens=None, **kwargs):
        model_name = self.resolve_model(model)
        if not self.api_key:
            raise AIAdapterError("OpenAI API 키가 설정되지 않았습니다.")
        if not model_name:
            raise AIAdapterError("모델이 지정되지 않았습니다.")

        url = f"{self.base_url or self.DEFAULT_BASE_URL}/chat/completions"
        payload = {
            "model": model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        payload.update(kwargs)

        try:
            resp = requests.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=60,
            )
        except requests.RequestException as exc:
            raise AIAdapterError(f"OpenAI 요청 실패: {exc}") from exc

        if resp.status_code >= 400:
            raise AIAdapterError(f"OpenAI 오류 {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIAdapterError(f"OpenAI 응답 형식 오류: {data}") from exc

        return AIResponse(
            text=text,
            provider=self.provider_key,
            model=model_name,
            usage=data.get("usage", {}),
        )
