"""LLM provider abstraction built on litellm."""
from __future__ import annotations

import os
from typing import Optional

from ..config import LLMConfig


class LLMProvider:
    """Thin wrapper around litellm that handles retries and token tracking."""

    def __init__(self, config: LLMConfig) -> None:
        self.config = config
        self._total_tokens_used = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def complete(self, system: str, user: str, max_tokens: Optional[int] = None) -> str:
        """Send a chat completion request and return the assistant's text."""
        try:
            import litellm
        except ImportError as exc:
            raise RuntimeError(
                "litellm is required for LLM calls. Install it with: pip install litellm"
            ) from exc

        max_tokens = max_tokens or self.config.max_tokens

        kwargs: dict = {
            "model": self.config.litellm_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
            "temperature": self.config.temperature,
        }

        if self.config.api_key:
            kwargs["api_key"] = self.config.api_key
        if self.config.base_url:
            kwargs["api_base"] = self.config.base_url

        # litellm maps OPENAI_API_KEY etc. automatically; we set them just in
        # case the user passed the key via config rather than env var.
        if self.config.provider == "openai" and self.config.api_key:
            os.environ.setdefault("OPENAI_API_KEY", self.config.api_key)
        elif self.config.provider == "anthropic" and self.config.api_key:
            os.environ.setdefault("ANTHROPIC_API_KEY", self.config.api_key)

        response = litellm.completion(**kwargs)
        usage = getattr(response, "usage", None)
        if usage:
            self._total_tokens_used += getattr(usage, "total_tokens", 0)

        return response.choices[0].message.content or ""

    @property
    def total_tokens_used(self) -> int:
        return self._total_tokens_used

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    def generate_readme(self, prompt: str) -> str:
        from .prompts import SYSTEM_PROMPT
        return self.complete(SYSTEM_PROMPT, prompt)

    def generate_module_doc(self, prompt: str) -> str:
        from .prompts import SYSTEM_PROMPT
        return self.complete(SYSTEM_PROMPT, prompt)

    def generate_architecture(self, prompt: str) -> str:
        from .prompts import SYSTEM_PROMPT
        return self.complete(SYSTEM_PROMPT, prompt)

    def generate_docstring(self, prompt: str) -> str:
        from .prompts import SYSTEM_PROMPT
        return self.complete(SYSTEM_PROMPT, prompt, max_tokens=512)
