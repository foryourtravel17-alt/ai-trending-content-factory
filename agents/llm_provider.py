"""Provider-neutral OpenAI-compatible chat completion adapter.

No request is made unless the caller explicitly enables LLM use and supplies
server-side credentials. Tests should mock requests.post; never use live keys
in CI.
"""
from __future__ import annotations

import logging
from typing import Any

import requests

from config.env import llm_settings

log = logging.getLogger(__name__)

FREE_ONLY_BASE = "https://openrouter.ai/api/v1"
FREE_ONLY_MODELS = {"google/gemma-4-26b-a4b-it:free"}


class LLMProviderError(RuntimeError):
    """A safe, provider-neutral LLM request or response error."""


def chat_completion(
    messages: list[dict[str, str]],
    *,
    response_format: dict[str, str] | None = None,
) -> str:
    """Return assistant message content from an OpenAI-compatible endpoint.

    This function deliberately performs one request only: automatic retries
    could create duplicate requests and bypass provider rate limits.
    """
    settings = llm_settings()
    if not settings["enabled"]:
        raise LLMProviderError("LLM is disabled")
    if not settings["api_key"]:
        raise LLMProviderError("LLM API key is not configured")
    if not settings["model"]:
        raise LLMProviderError("LLM model is not configured")
    if not settings["base_url"].lower().startswith("https://"):
        raise LLMProviderError("LLM provider URL must use HTTPS")

    if settings["free_only"]:
        if settings["base_url"].lower().rstrip("/") != FREE_ONLY_BASE:
            raise LLMProviderError("Free-only mode requires the approved OpenRouter endpoint")
        if settings["model"] not in FREE_ONLY_MODELS:
            raise LLMProviderError("Free-only mode requires an allowlisted zero-price model")

    payload: dict[str, Any] = {
        "model": settings["model"],
        "messages": messages,
        "temperature": 0.35,
        "max_tokens": settings["max_output_tokens"],
    }
    if response_format:
        payload["response_format"] = response_format

    try:
        response = requests.post(
            f'{settings["base_url"]}/chat/completions',
            headers={
                "Authorization": f'Bearer {settings["api_key"]}',
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=settings["timeout"],
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise LLMProviderError("Provider returned empty assistant content")
        return content.strip()
    except LLMProviderError:
        raise
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
        # Do not log response bodies, headers, prompts, or credentials.
        log.warning("LLM provider request failed (%s)", type(exc).__name__)
        raise LLMProviderError("LLM provider request failed") from exc
