"""Architecture overview and Mermaid diagram generator."""
from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set

from ..llm.prompts import ARCHITECTURE_PROMPT
from ..llm.provider import LLMProvider
from ..parser.base import ParsedModule
from ..scanner import ScanResult


def _build_dependency_map(parsed_modules: List[ParsedModule]) -> str:
    """Create a human-readable dependency map for the LLM prompt."""
    lines: List[str] = []
    for mod in parsed_modules[:30]:
        rel = str(mod.file_path)
        imports_short = mod.imports[:10]
        lines.append(f"- {rel}")
        if imports_short:
            for imp in imports_short:
                lines.append(f"    imports: {imp.strip()}")
    return "\n".join(lines)


def _fallback_mermaid(scan_result: ScanResult) -> str:
    """Generate a simple Mermaid diagram without LLM (offline fallback)."""
    lang_files: Dict[str, List[str]] = defaultdict(list)
    for fi in scan_result.files:
        parts = fi.relative_path.parts
        top_pkg = parts[0] if len(parts) > 1 else "root"
        lang_files[fi.language].append(top_pkg)

    lines = ["```mermaid", "graph TD"]
    seen: Set[str] = set()
    for lang, pkgs in lang_files.items():
        lang_node = lang.upper()
        for pkg in set(pkgs):
            node_id = re.sub(r"\W+", "_", pkg)
            if node_id not in seen:
                lines.append(f"    {node_id}[{pkg}]")
                seen.add(node_id)
            lines.append(f"    {lang_node} --> {node_id}")
    lines.append("```")
    return "\n".join(lines)


def generate_architecture(
    llm: LLMProvider,
    scan_result: ScanResult,
    parsed_modules: List[ParsedModule],
    project_name: str,
) -> str:
    """Generate an architecture overview section with a Mermaid diagram."""
    languages = ", ".join(sorted(scan_result.languages.keys()))
    dep_map = _build_dependency_map(parsed_modules)

    prompt = ARCHITECTURE_PROMPT.format(
        project_name=project_name,
        languages=languages,
        module_dependency_map=dep_map,
    )

    try:
        return llm.generate_architecture(prompt)
    except Exception:
        # Fallback: produce a minimal diagram without an LLM call
        return (
            "## Architecture Overview\n\n"
            "*(LLM unavailable — showing auto-generated structure)*\n\n"
            + _fallback_mermaid(scan_result)
        )
