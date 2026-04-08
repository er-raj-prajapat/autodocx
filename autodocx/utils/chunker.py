"""Intelligent code chunker — splits large source files to fit within token budgets."""
from __future__ import annotations

from typing import List

from .tokens import count_tokens


def chunk_code(content: str, max_tokens: int = 6000) -> List[str]:
    """Split *content* into chunks that each fit within *max_tokens*.

    Strategy:
    1. If the whole file fits, return it as a single chunk.
    2. Otherwise split on blank lines (paragraph boundaries) so chunks
       don't break inside a logical block.
    3. If a single paragraph still exceeds the budget, split by line.
    """
    if count_tokens(content) <= max_tokens:
        return [content]

    paragraphs = content.split("\n\n")
    chunks: List[str] = []
    current_parts: List[str] = []
    current_tokens = 0

    for para in paragraphs:
        para_tokens = count_tokens(para)

        if para_tokens > max_tokens:
            # Flush current buffer first
            if current_parts:
                chunks.append("\n\n".join(current_parts))
                current_parts, current_tokens = [], 0
            # Split oversized paragraph by line
            chunks.extend(_split_by_line(para, max_tokens))
            continue

        if current_tokens + para_tokens + 2 > max_tokens:
            chunks.append("\n\n".join(current_parts))
            current_parts, current_tokens = [para], para_tokens
        else:
            current_parts.append(para)
            current_tokens += para_tokens + 2  # +2 for "\n\n"

    if current_parts:
        chunks.append("\n\n".join(current_parts))

    return chunks or [content]


def _split_by_line(text: str, max_tokens: int) -> List[str]:
    lines = text.splitlines(keepends=True)
    chunks: List[str] = []
    current: List[str] = []
    current_tokens = 0

    for line in lines:
        line_tokens = count_tokens(line)
        if current_tokens + line_tokens > max_tokens and current:
            chunks.append("".join(current))
            current, current_tokens = [line], line_tokens
        else:
            current.append(line)
            current_tokens += line_tokens

    if current:
        chunks.append("".join(current))
    return chunks
