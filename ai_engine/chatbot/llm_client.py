"""Configurable LLM Provider Client (Gemini, OpenAI-compatible, Ollama, or Grounded RAG).

Reads credentials strictly from environment variables via backend.app.core.config.settings.
Never logs or returns API keys. Raises LLMProviderError cleanly on invalid/unavailable APIs.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import httpx

from backend.app.core.config import settings


class LLMProviderError(RuntimeError):
    """Raised when a configured external LLM provider fails or returns an invalid response."""

    def __init__(self, provider: str, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.provider = provider
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class LLMResult:
    text: str
    provider: str
    model: str


def resolve_provider_config() -> tuple[str, str, str, str, float]:
    """Return (provider, api_key, model, base_url, timeout_sec) safely from env/settings."""
    provider = (settings.LLM_PROVIDER or os.getenv("LLM_PROVIDER", "")).strip().lower()
    api_key = (
        settings.LLM_API_KEY
        or os.getenv("LLM_API_KEY", "")
        or os.getenv("GEMINI_API_KEY", "")
    ).strip()
    model = (settings.LLM_MODEL or os.getenv("LLM_MODEL", "")).strip()
    base_url = (settings.LLM_BASE_URL or os.getenv("LLM_BASE_URL", "")).strip()
    timeout = float(settings.LLM_TIMEOUT_SECONDS or 20.0)

    if not provider:
        if api_key and api_key.startswith("AIza"):
            provider = "gemini"
        else:
            provider = "grounded_rag"

    if not model:
        if provider == "gemini":
            model = "gemini-2.5-flash"
        elif provider == "openai":
            model = "gpt-4o-mini"
        elif provider == "ollama":
            model = "llama3.2"
        else:
            model = "swine-tfidf-rag-v1"

    return provider, api_key, model, base_url, timeout


class ChatbotLLMClient:
    """Dispatches constrained prompts to configured LLM backend or deterministic grounded RAG."""

    def generate(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        grounded_fallback_text: str,
        history: list[dict[str, str]] | None = None,
    ) -> LLMResult:
        provider, api_key, model, base_url, timeout = resolve_provider_config()

        if provider in ("", "grounded_rag", "local_rag"):
            return LLMResult(
                text=grounded_fallback_text,
                provider="grounded_rag",
                model=model,
            )

        if provider == "gemini":
            return self._call_gemini(
                api_key=api_key,
                model=model,
                base_url=base_url or "https://generativelanguage.googleapis.com/v1beta",
                timeout=timeout,
                system_instruction=system_instruction,
                user_prompt=user_prompt,
                history=history or [],
            )

        if provider == "openai":
            return self._call_openai(
                api_key=api_key,
                model=model,
                base_url=base_url or "https://api.openai.com/v1",
                timeout=timeout,
                system_instruction=system_instruction,
                user_prompt=user_prompt,
                history=history or [],
            )

        if provider == "ollama":
            return self._call_ollama(
                model=model,
                base_url=base_url or "http://localhost:11434",
                timeout=timeout,
                system_instruction=system_instruction,
                user_prompt=user_prompt,
                history=history or [],
            )

        raise LLMProviderError(
            provider=provider,
            status_code=500,
            detail=f"Unsupported LLM_PROVIDER '{provider}'. Expected grounded_rag, gemini, openai, or ollama.",
        )

    def _call_gemini(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str,
        timeout: float,
        system_instruction: str,
        user_prompt: str,
        history: list[dict[str, str]],
    ) -> LLMResult:
        if not api_key:
            raise LLMProviderError(
                provider="gemini",
                status_code=503,
                detail="LLM_PROVIDER is set to 'gemini' but LLM_API_KEY / GEMINI_API_KEY is missing.",
            )

        contents = []
        for turn in history[-6:]:
            role = "model" if turn["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": turn["content"]}]})
        contents.append({"role": "user", "parts": [{"text": user_prompt}]})

        url = f"{base_url.rstrip('/')}/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_instruction}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 900},
        }
        try:
            resp = httpx.post(
                url,
                params={"key": api_key},
                json=payload,
                timeout=timeout,
            )
        except httpx.RequestError as exc:
            raise LLMProviderError(
                provider="gemini",
                status_code=503,
                detail=f"Gemini API connection failed: {type(exc).__name__}.",
            ) from exc

        if resp.status_code in (401, 403):
            raise LLMProviderError(
                provider="gemini",
                status_code=502,
                detail="Gemini API rejected credentials (HTTP 401/403). Check LLM_API_KEY in .env.",
            )
        if resp.status_code == 429:
            raise LLMProviderError(
                provider="gemini",
                status_code=503,
                detail="Gemini API rate limit or quota exceeded (HTTP 429). Please retry later.",
            )
        if resp.status_code >= 400:
            raise LLMProviderError(
                provider="gemini",
                status_code=502,
                detail=f"Gemini API returned upstream error (HTTP {resp.status_code}).",
            )

        try:
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            if not text:
                raise ValueError("Empty response text")
        except Exception as exc:
            raise LLMProviderError(
                provider="gemini",
                status_code=502,
                detail="Gemini API returned an unexpected response structure.",
            ) from exc

        return LLMResult(text=text, provider="gemini", model=model)

    def _call_openai(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str,
        timeout: float,
        system_instruction: str,
        user_prompt: str,
        history: list[dict[str, str]],
    ) -> LLMResult:
        if not api_key:
            raise LLMProviderError(
                provider="openai",
                status_code=503,
                detail="LLM_PROVIDER is set to 'openai' but LLM_API_KEY is missing.",
            )

        messages = [{"role": "system", "content": system_instruction}]
        for turn in history[-6:]:
            messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": user_prompt})

        url = f"{base_url.rstrip('/')}/chat/completions"
        try:
            resp = httpx.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": model, "messages": messages, "temperature": 0.2, "max_tokens": 900},
                timeout=timeout,
            )
        except httpx.RequestError as exc:
            raise LLMProviderError(
                provider="openai",
                status_code=503,
                detail=f"LLM API connection failed: {type(exc).__name__}.",
            ) from exc

        if resp.status_code in (401, 403):
            raise LLMProviderError(
                provider="openai",
                status_code=502,
                detail="External LLM API rejected credentials (HTTP 401/403).",
            )
        if resp.status_code >= 400:
            raise LLMProviderError(
                provider="openai",
                status_code=502,
                detail=f"External LLM API returned upstream error (HTTP {resp.status_code}).",
            )

        try:
            data = resp.json()
            text = data["choices"][0]["message"]["content"].strip()
            if not text:
                raise ValueError("Empty content")
        except Exception as exc:
            raise LLMProviderError(
                provider="openai",
                status_code=502,
                detail="External LLM API returned an unexpected response structure.",
            ) from exc

        return LLMResult(text=text, provider="openai", model=model)

    def _call_ollama(
        self,
        *,
        model: str,
        base_url: str,
        timeout: float,
        system_instruction: str,
        user_prompt: str,
        history: list[dict[str, str]],
    ) -> LLMResult:
        messages = [{"role": "system", "content": system_instruction}]
        for turn in history[-6:]:
            messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": user_prompt})

        url = f"{base_url.rstrip('/')}/api/chat"
        try:
            resp = httpx.post(
                url,
                json={"model": model, "messages": messages, "stream": False},
                timeout=timeout,
            )
        except httpx.RequestError as exc:
            raise LLMProviderError(
                provider="ollama",
                status_code=503,
                detail=f"Local Ollama server unreachable at {base_url}: {type(exc).__name__}.",
            ) from exc

        if resp.status_code >= 400:
            raise LLMProviderError(
                provider="ollama",
                status_code=502,
                detail=f"Local Ollama returned error (HTTP {resp.status_code}).",
            )

        try:
            text = resp.json()["message"]["content"].strip()
        except Exception as exc:
            raise LLMProviderError(
                provider="ollama",
                status_code=502,
                detail="Local Ollama returned an unexpected response payload.",
            ) from exc

        return LLMResult(text=text, provider="ollama", model=model)
