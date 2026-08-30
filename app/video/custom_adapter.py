"""Custom video adapter — any OpenAI-compatible video generation endpoint.

Driven by the ``api_url`` setting; the Request body mirrors the OpenAI adapter.
Use this for third-party gateways that expose a compatible ``/videos/generations``
REST API.
"""

from __future__ import annotations

from .openai_adapter import OpenAIAdapter


class CustomAdapter(OpenAIAdapter):
    provider_key = "custom"
