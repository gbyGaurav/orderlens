"""Gemini REST API provider using httpx (no external SDK)."""

import asyncio
import json
import logging
from typing import Any

import httpx
import numpy as np

logger = logging.getLogger(__name__)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiProvider:
    """Invokes Google Gemini API directly over HTTP with timeouts and backoff retries."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        embedding_model: str = "text-embedding-004",
        timeout: float = 15.0,
        max_retries: int = 2,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.embedding_model = embedding_model
        self.timeout = timeout
        self.max_retries = max_retries

    async def _post_with_retry(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(
                        url,
                        json=payload,
                        headers={"Content-Type": "application/json"},
                    )
                    if resp.status_code == 200:
                        return resp.json()  # type: ignore[no-any-return]
                    elif (
                        resp.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries
                    ):
                        delay = 1.0 * (2**attempt)
                        logger.warning(
                            "Gemini API returned %d; retrying in %.1fs (attempt %d/%d)",
                            resp.status_code,
                            delay,
                            attempt + 1,
                            self.max_retries,
                        )
                        await asyncio.sleep(delay)
                        continue
                    else:
                        resp.raise_for_status()
            except (httpx.TimeoutException, httpx.NetworkError) as err:
                last_error = err
                if attempt < self.max_retries:
                    delay = 1.0 * (2**attempt)
                    logger.warning("Network timeout to Gemini; retrying in %.1fs: %s", delay, err)
                    await asyncio.sleep(delay)
                    continue
            except Exception as exc:
                logger.error("Failed Gemini request: %s", exc)
                raise

        raise RuntimeError(
            f"Gemini API request failed after {self.max_retries} retries: {last_error}"
        )

    async def generate_text(self, prompt: str, system_instruction: str | None = None) -> str:
        url = f"{GEMINI_BASE_URL}/{self.model}:generateContent?key={self.api_key}"
        payload: dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
            },
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        data = await self._post_with_retry(url, payload)
        try:
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return str(parts[0].get("text", "")).strip()
        except Exception as exc:
            logger.error("Failed to parse Gemini text response: %s", exc)

        return ""

    async def generate_json(
        self,
        prompt: str,
        schema: dict[str, Any] | None = None,
        system_instruction: str | None = None,
    ) -> dict[str, Any]:
        url = f"{GEMINI_BASE_URL}/{self.model}:generateContent?key={self.api_key}"
        payload: dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        data = await self._post_with_retry(url, payload)
        try:
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    raw_text = parts[0].get("text", "").strip()
                    # Strip any potential markdown code blocks ```json ... ```
                    if raw_text.startswith("```"):
                        raw_text = raw_text.strip("`")
                        if raw_text.startswith("json"):
                            raw_text = raw_text[4:].strip()
                    return json.loads(raw_text)  # type: ignore[no-any-return]
        except Exception as exc:
            logger.error("Failed to parse Gemini JSON response: %s", exc)

        return {}

    async def embed(self, text: str) -> np.ndarray | None:
        url = f"{GEMINI_BASE_URL}/{self.embedding_model}:embedContent?key={self.api_key}"
        payload = {"content": {"parts": [{"text": text}]}}
        try:
            data = await self._post_with_retry(url, payload)
            values = data.get("embedding", {}).get("values", [])
            if values:
                return np.array(values, dtype=np.float32)
        except Exception as exc:
            logger.warning("Gemini embedContent failed, falling back to BM25: %s", exc)
        return None
