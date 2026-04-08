"""MkDocs-compatible output writer."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from ..scanner import ScanResult

_MKDOCS_YML_TEMPLATE = """\
site_name: {project_name}
site_description: Auto-generated documentation by autodocx
theme:
  name: material
  features:
    - navigation.tabs
    - navigation.sections
    - toc.integrate
    - search.suggest

nav:
  - Home: index.md
  - Architecture: architecture.md
  - Modules:{nav_modules}

plugins:
  - search
"""


class MkDocsWriter:
    """Writes documentation in a layout ready for ``mkdocs build``."""

    def __init__(self, output_dir: Path, project_name: str = "Project") -> None:
        self.output_dir = output_dir
        self.project_name = project_name

    def write(
        self,
        readme: str,
        architecture: str,
        module_docs: Dict[str, str],
        scan_result: ScanResult,
    ) -> List[Path]:
        docs_dir = self.output_dir / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        written: List[Path] = []

        # index.md (README content)
        index_path = docs_dir / "index.md"
        index_path.write_text(readme, encoding="utf-8")
        written.append(index_path)

        # architecture.md
        arch_path = docs_dir / "architecture.md"
        arch_path.write_text(architecture, encoding="utf-8")
        written.append(arch_path)

        # Module docs
        nav_entries: List[str] = []
        for file_path_str, doc_content in module_docs.items():
            rel = Path(file_path_str)
            if rel.is_absolute():
                try:
                    rel = rel.relative_to(scan_result.repo_path)
                except ValueError:
                    rel = Path(rel.name)

            doc_rel = Path("modules") / rel.with_suffix(".md")
            doc_path = docs_dir / doc_rel
            doc_path.parent.mkdir(parents=True, exist_ok=True)
            doc_path.write_text(doc_content, encoding="utf-8")
            written.append(doc_path)
            nav_entries.append(f"\n    - {rel}: {doc_rel}")

        # mkdocs.yml
        nav_modules = "".join(nav_entries)
        mkdocs_yml = _MKDOCS_YML_TEMPLATE.format(
            project_name=self.project_name,
            nav_modules=nav_modules or "\n    - Overview: index.md",
        )
        yml_path = self.output_dir / "mkdocs.yml"
        yml_path.write_text(mkdocs_yml, encoding="utf-8")
        written.append(yml_path)

        return written
