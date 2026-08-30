"""Adapter interface + shared value objects.

Every provider adapter subclasses :class:`AIAdapter` and implements
:meth:`generate`. The registry ("app/ai/registry.py") maps a provider key to the
right adapter class.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class AIAdapterError(Exception):
    """Raised when an AI adapter cannot complete a generation."""


@dataclass
class AIChatMessage:
    """A single chat message: role in {'system','user','assistant'}."""
    role: str
    content: str


@dataclass
class AIResponse:
    """Normalized generation response across all providers."""
    text: str
    provider: str
    model: str
    usage: dict = field(default_factory=dict)


class AIAdapter(ABC):
    """Base class for provider adapters.

    Subclasses set ``provider_key`` and implement ``generate`` plus the request
    translation helpers.
    """

    #: short machine key matching ``AIProvider.key``
    provider_key: str = ""

    def __init__(self, *, api_key: str = "", base_url: str = "", default_model: str = ""):
        self.api_key = api_key or ""
        self.base_url = (base_url or "").rstrip("/")
        self.default_model = default_model or ""

    def resolve_model(self, model: str | None) -> str:
        return model or self.default_model or ""

    @abstractmethod
    def generate(
        self,
        messages: list[AIChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs,
    ) -> AIResponse:
        """Send a chat completion request and return an :class:`AIResponse`.

        Implementations must raise :class:`AIAdapterError` on failure.
        """
        raise NotImplementedError

    def test_connection(self, model: str | None = None) -> AIResponse:
        """Lightweight smoke test used by the settings UI."""
        return self.generate(
            [AIChatMessage(role="user", content="ping")],
            model=model,
            max_tokens=1,
        )

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<{type(self).__name__} key={self.provider_key!r}>"
