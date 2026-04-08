"""Per-module documentation generator."""
from __future__ import annotations

from pathlib import Path
from typing import List

from ..llm.prompts import MODULE_DOC_PROMPT
from ..llm.provider import LLMProvider
from ..parser.base import ParsedModule
from ..utils.chunker import chunk_code
from ..utils.tokens import count_tokens


def generate_module_doc(
    llm: LLMProvider,
    module: ParsedModule,
    max_file_tokens: int = 6000,
) -> str:
    """Generate Markdown documentation for a single module.

    Handles chunking automatically when the source file is larger than
    *max_file_tokens*.
    """
    content = module.raw_content
    chunks = chunk_code(content, max_tokens=max_file_tokens)

    doc_parts: List[str] = []
    for i, chunk in enumerate(chunks):
        prompt = MODULE_DOC_PROMPT.format(
            file_path=str(module.file_path),
            language=module.language,
            module_summary=module.summary_context,
            code_chunk=chunk,
        )
        # Add chunk indicator for multi-chunk files
        if len(chunks) > 1:
            header = f"<!-- chunk {i + 1}/{len(chunks)} -->\n"
        else:
            header = ""
        doc_parts.append(header + llm.generate_module_doc(prompt))

    return "\n\n---\n\n".join(doc_parts)


def generate_all_module_docs(
    llm: LLMProvider,
    parsed_modules: List[ParsedModule],
    max_file_tokens: int = 6000,
) -> dict[str, str]:
    """Return a mapping of relative_path → markdown documentation."""
    docs: dict[str, str] = {}
    for module in parsed_modules:
        key = str(module.file_path)
        docs[key] = generate_module_doc(llm, module, max_file_tokens)
    return docs
