"""Base Protocol and types for LLM providers."""

from typing import Any, Protocol, runtime_checkable

import numpy as np


@runtime_checkable
class LLMProvider(Protocol):
    """Protocol for LLM interactions supporting text, JSON generation, and embedding."""

    async def generate_text(self, prompt: str, system_instruction: str | None = None) -> str:
        """Generate a natural language text response."""
        ...

    async def generate_json(
        self,
        prompt: str,
        schema: dict[str, Any] | None = None,
        system_instruction: str | None = None,
    ) -> dict[str, Any]:
        """Generate structured JSON adhering to an optional schema."""
        ...

    async def embed(self, text: str) -> np.ndarray | None:
        """Generate an embedding vector for the given text, or None if unavailable."""
        ...
