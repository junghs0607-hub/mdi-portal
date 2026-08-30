"""Custom adapter.

Targets an OpenAI-compatible ``/chat/completions`` endpoint at a user-supplied
``base_url``. This lets the platform talk to self-hosted or arbitrary
compatible services (Ollama, vLLM, LocalAI, etc.).
"""
from __future__ import annotations

import requests

from .base import AIAdapter, AIAdapterError, AIChatMessage, AIResponse


class CustomAdapter(AIAdapter):
    provider_key = "custom"

    def generate(self, messages, *, model=None, temperature=0.7, max_tokens=None, **kwargs):
        model_name = self.resolve_model(model)
        if not self.api_key:
            raise AIAdapterError("Custom 서비스 API 키가 설정되지 않았습니다.")
        if not self.base_url:
            raise AIAdapterError("Custom 서비스 base_url이 설정되지 않았습니다.")
        if not model_name:
            raise AIAdapterError("모델이 지정되지 않았습니다.")

        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        payload.update(kwargs)

        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=60)
        except requests.RequestException as exc:
            raise AIAdapterError(f"Custom 서비스 요청 실패: {exc}") from exc

        if resp.status_code >= 400:
            raise AIAdapterError(f"Custom 서비스 오류 {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIAdapterError(f"Custom 서비스 응답 형식 오류: {data}") from exc

        return AIResponse(
            text=text,
            provider=self.provider_key,
            model=model_name,
            usage=data.get("usage", {}),
        )
