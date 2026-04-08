"""Tests for the repository scanner."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

from autodocx.config import AutodocxConfig
from autodocx.scanner import FileInfo, ScanResult, scan_repository


@pytest.fixture()
def sample_repo(tmp_path: Path) -> Path:
    """Create a minimal fake repository."""
    (tmp_path / "main.py").write_text("def hello(): pass\n")
    (tmp_path / "utils.py").write_text("# utility module\n")
    (tmp_path / "app.js").write_text("function greet() {}\n")
    (tmp_path / "main.go").write_text("package main\nfunc main() {}\n")
    (tmp_path / "lib.rs").write_text("fn add(a: i32, b: i32) -> i32 { a + b }\n")
    # Should be ignored
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "dep.js").write_text("// dep\n")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "main.cpython-311.pyc").write_bytes(b"\x00")
    return tmp_path


def _make_config(repo_path: Path) -> AutodocxConfig:
    return AutodocxConfig(repo_path=repo_path)


def test_scan_finds_supported_files(sample_repo: Path) -> None:
    config = _make_config(sample_repo)
    result = scan_repository(config)
    assert result.total_files == 5  # py, py, js, go, rs


def test_scan_ignores_node_modules(sample_repo: Path) -> None:
    config = _make_config(sample_repo)
    result = scan_repository(config)
    paths = [str(f.relative_path) for f in result.files]
    assert not any("node_modules" in p for p in paths)


def test_scan_ignores_pycache(sample_repo: Path) -> None:
    config = _make_config(sample_repo)
    result = scan_repository(config)
    paths = [str(f.relative_path) for f in result.files]
    assert not any("__pycache__" in p for p in paths)


def test_scan_language_counts(sample_repo: Path) -> None:
    config = _make_config(sample_repo)
    result = scan_repository(config)
    assert result.languages.get("python") == 2
    assert result.languages.get("javascript") == 1
    assert result.languages.get("go") == 1
    assert result.languages.get("rust") == 1


def test_scan_files_sorted(sample_repo: Path) -> None:
    config = _make_config(sample_repo)
    result = scan_repository(config)
    paths = [str(f.relative_path) for f in result.files]
    assert paths == sorted(paths)


def test_file_info_lazy_read(sample_repo: Path) -> None:
    config = _make_config(sample_repo)
    result = scan_repository(config)
    py_files = [f for f in result.files if f.language == "python"]
    assert len(py_files) > 0
    fi = py_files[0]
    # Content should load on demand
    content = fi.read()
    assert isinstance(content, str)
    assert len(content) > 0


def test_scan_result_by_language(sample_repo: Path) -> None:
    config = _make_config(sample_repo)
    result = scan_repository(config)
    by_lang = result.by_language
    assert "python" in by_lang
    assert all(isinstance(f, FileInfo) for f in by_lang["python"])


def test_scan_empty_directory(tmp_path: Path) -> None:
    config = _make_config(tmp_path)
    result = scan_repository(config)
    assert result.total_files == 0
    assert result.languages == {}
