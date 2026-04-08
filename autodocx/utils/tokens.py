"""Token counting utilities (tiktoken with graceful fallback)."""
from __future__ import annotations

from typing import Optional

_encoder = None


def _get_encoder():
    global _encoder
    if _encoder is None:
        try:
            import tiktoken
            _encoder = tiktoken.get_encoding("cl100k_base")
        except Exception:
            _encoder = False  # sentinel: tiktoken unavailable
    return _encoder


def count_tokens(text: str) -> int:
    """Return the approximate token count for *text*.

    Uses tiktoken (cl100k_base) when available; falls back to the common
    heuristic of ``len(text) // 4``.
    """
    enc = _get_encoder()
    if enc is False:
        return len(text) // 4
    return len(enc.encode(text))


def fits_in_budget(text: str, budget: int) -> bool:
    return count_tokens(text) <= budget


def truncate_to_budget(text: str, budget: int) -> str:
    """Truncate *text* so it fits within *budget* tokens."""
    enc = _get_encoder()
    if enc is False:
        # Approximate: keep first budget*4 characters
        return text[: budget * 4]
    tokens = enc.encode(text)
    if len(tokens) <= budget:
        return text
    return enc.decode(tokens[:budget])
