"""Codebase scanner — discovers source files and builds a structural inventory."""
from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterator, List

from .config import IGNORE_DIRS, SUPPORTED_EXTENSIONS, AutodocxConfig


@dataclass
class FileInfo:
    """Metadata and lazy content loader for a single source file."""

    path: Path
    relative_path: Path
    language: str
    size_bytes: int
    _content: str = field(default="", repr=False, compare=False)

    def read(self) -> str:
        if not self._content:
            self._content = self.path.read_text(encoding="utf-8", errors="ignore")
        return self._content

    @property
    def content(self) -> str:
        return self.read()


@dataclass
class ScanResult:
    """Aggregated result of a repository scan."""

    repo_path: Path
    files: List[FileInfo] = field(default_factory=list)
    languages: Dict[str, int] = field(default_factory=dict)

    @property
    def total_files(self) -> int:
        return len(self.files)

    @property
    def total_size_bytes(self) -> int:
        return sum(f.size_bytes for f in self.files)

    @property
    def by_language(self) -> Dict[str, List[FileInfo]]:
        result: Dict[str, List[FileInfo]] = {}
        for f in self.files:
            result.setdefault(f.language, []).append(f)
        return result

    def iter_files(self) -> Iterator[FileInfo]:
        yield from self.files


_GLOB_IGNORES = {"*.min.js", "*.min.css", "*.pyc", "*.pyo"}


def _should_ignore_file(name: str) -> bool:
    return any(fnmatch.fnmatch(name, pat) for pat in _GLOB_IGNORES)


def scan_repository(config: AutodocxConfig) -> ScanResult:
    """Walk *config.repo_path* and collect all supported source files."""
    repo_path = config.repo_path
    result = ScanResult(repo_path=repo_path)

    for root, dirs, files in os.walk(repo_path):
        # Prune ignored directories in-place so os.walk skips them
        dirs[:] = [
            d for d in dirs
            if d not in IGNORE_DIRS and not d.startswith(".")
        ]

        root_path = Path(root)
        for filename in files:
            if _should_ignore_file(filename):
                continue

            file_path = root_path / filename
            ext = file_path.suffix.lower()
            language = SUPPORTED_EXTENSIONS.get(ext)
            if language is None:
                continue

            try:
                size = file_path.stat().st_size
            except OSError:
                continue

            # Skip empty or suspiciously large files (> 500 KB)
            if size == 0 or size > 500 * 1024:
                continue

            relative_path = file_path.relative_to(repo_path)
            result.files.append(
                FileInfo(
                    path=file_path,
                    relative_path=relative_path,
                    language=language,
                    size_bytes=size,
                )
            )
            result.languages[language] = result.languages.get(language, 0) + 1

    # Sort files for deterministic ordering
    result.files.sort(key=lambda f: str(f.relative_path))
    return result
