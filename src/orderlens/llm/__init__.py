"""LLM Provider interfaces and implementations."""

from orderlens.config import settings
from orderlens.llm.base import LLMProvider
from orderlens.llm.gemini import GeminiProvider
from orderlens.llm.mock import MockProvider


def get_llm_provider() -> LLMProvider:
    """Factory creating GeminiProvider if GEMINI_API_KEY is configured, else MockProvider."""
    if settings.gemini_api_key and settings.gemini_api_key.strip():
        return GeminiProvider(
            api_key=settings.gemini_api_key.strip(),
            model=settings.gemini_model,
            timeout=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
    return MockProvider()


__all__ = ["LLMProvider", "GeminiProvider", "MockProvider", "get_llm_provider"]
