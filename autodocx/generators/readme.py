"""README.md generator."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from ..llm.prompts import README_PROMPT
from ..llm.provider import LLMProvider
from ..parser.base import ParsedModule
from ..scanner import ScanResult


def _build_codebase_summary(parsed_modules: List[ParsedModule]) -> str:
    """Create a concise textual summary of the entire codebase for the LLM."""
    lines: List[str] = []
    for mod in parsed_modules[:40]:  # Cap at 40 modules to stay within token budget
        lines.append(mod.summary_context)
        lines.append("")
    return "\n".join(lines)


def _build_structure_tree(scan_result: ScanResult, max_depth: int = 3) -> str:
    """Return an annotated directory tree string."""
    repo = scan_result.repo_path
    tree_lines: List[str] = [str(repo.name) + "/"]

    seen_dirs: set = set()
    for fi in scan_result.files:
        parts = fi.relative_path.parts
        for depth, part in enumerate(parts[:-1], start=1):
            if depth > max_depth:
                break
            prefix = "    " * (depth - 1) + "├── "
            dir_key = "/".join(parts[:depth])
            if dir_key not in seen_dirs:
                tree_lines.append(prefix + part + "/")
                seen_dirs.add(dir_key)
        # File entry
        depth = min(len(parts), max_depth + 1)
        prefix = "    " * (depth - 1) + "└── "
        tree_lines.append(prefix + parts[-1])

    return "\n".join(tree_lines[:80])  # Truncate very large trees


def generate_readme(
    llm: LLMProvider,
    scan_result: ScanResult,
    parsed_modules: List[ParsedModule],
    project_name: str,
) -> str:
    """Generate a full README.md string using the LLM."""
    languages = ", ".join(
        f"{lang} ({count} file{'s' if count != 1 else ''})"
        for lang, count in sorted(scan_result.languages.items())
    )
    codebase_summary = _build_codebase_summary(parsed_modules)
    structure_tree = _build_structure_tree(scan_result)

    full_summary = f"{codebase_summary}\n\nDirectory structure:\n```\n{structure_tree}\n```"

    prompt = README_PROMPT.format(
        project_name=project_name,
        languages=languages,
        codebase_summary=full_summary,
    )

    return llm.generate_readme(prompt)
