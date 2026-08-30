"""Anthropic Claude adapter (messages API)."""
from __future__ import annotations

import requests

from .base import AIAdapter, AIAdapterError, AIChatMessage, AIResponse


class AnthropicAdapter(AIAdapter):
    provider_key = "anthropic"

    DEFAULT_BASE_URL = "https://api.anthropic.com/v1"
    MAX_TOKENS_DEFAULT = 1024

    def generate(self, messages, *, model=None, temperature=0.7, max_tokens=None, **kwargs):
        model_name = self.resolve_model(model)
        if not self.api_key:
            raise AIAdapterError("Anthropic API 키가 설정되지 않았습니다.")
        if not model_name:
            raise AIAdapterError("모델이 지정되지 않았습니다.")

        url = f"{self.base_url or self.DEFAULT_BASE_URL}/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }
        # Anthropic separates system from messages.
        system_prompt = "\n".join(m.content for m in messages if m.role == "system")
        chat_messages = [
            {"role": "user" if m.role in ("user", "system") else "assistant", "content": m.content}
            for m in messages
            if m.role != "system"
        ]
        payload = {
            "model": model_name,
            "messages": chat_messages,
            "max_tokens": max_tokens or self.MAX_TOKENS_DEFAULT,
            "temperature": temperature,
        }
        if system_prompt:
            payload["system"] = system_prompt

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=60)
        except requests.RequestException as exc:
            raise AIAdapterError(f"Anthropic 요청 실패: {exc}") from exc

        if resp.status_code >= 400:
            raise AIAdapterError(f"Anthropic 오류 {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        try:
            text = "".join(block.get("text", "") for block in data["content"] if block.get("type") == "text")
        except (KeyError, TypeError) as exc:
            raise AIAdapterError(f"Anthropic 응답 형식 오류: {data}") from exc

        return AIResponse(
            text=text,
            provider=self.provider_key,
            model=model_name,
            usage={
                "prompt_tokens": data.get("usage", {}).get("input_tokens"),
                "completion_tokens": data.get("usage", {}).get("output_tokens"),
            },
        )
