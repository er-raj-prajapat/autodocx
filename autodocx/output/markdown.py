"""Plain Markdown output writer."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from ..scanner import ScanResult


class MarkdownWriter:
    """Writes generated documentation as plain Markdown files."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir

    def write(
        self,
        readme: str,
        architecture: str,
        module_docs: Dict[str, str],
        scan_result: ScanResult,
    ) -> List[Path]:
        """Write all documentation files and return the list of paths created."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        written: List[Path] = []

        # README at repo root
        readme_path = self.output_dir / "README.md"
        readme_path.write_text(readme, encoding="utf-8")
        written.append(readme_path)

        # Architecture overview
        arch_path = self.output_dir / "ARCHITECTURE.md"
        arch_path.write_text(architecture, encoding="utf-8")
        written.append(arch_path)

        # Per-module docs
        modules_dir = self.output_dir / "modules"
        modules_dir.mkdir(exist_ok=True)

        for file_path_str, doc_content in module_docs.items():
            # Mirror the source tree structure under docs/modules/
            rel = Path(file_path_str)
            if rel.is_absolute():
                try:
                    rel = rel.relative_to(scan_result.repo_path)
                except ValueError:
                    rel = Path(rel.name)

            doc_path = modules_dir / rel.with_suffix(".md")
            doc_path.parent.mkdir(parents=True, exist_ok=True)
            doc_path.write_text(doc_content, encoding="utf-8")
            written.append(doc_path)

        # Index of all module docs
        index_lines = ["# Module Documentation Index\n"]
        for p in sorted(written[2:]):  # skip README + ARCH
            rel_link = p.relative_to(self.output_dir)
            index_lines.append(f"- [{rel_link}]({rel_link})")

        (self.output_dir / "INDEX.md").write_text("\n".join(index_lines), encoding="utf-8")
        written.append(self.output_dir / "INDEX.md")

        return written
