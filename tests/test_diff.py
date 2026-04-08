"""Tests for the git diff detector."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from autodocx.diff.detector import DiffDetector


def _git_available() -> bool:
    return shutil.which("git") is not None


def test_diff_detector_non_git_repo(tmp_path: Path) -> None:
    detector = DiffDetector(tmp_path)
    assert not detector.is_git_repo


def test_diff_detector_non_git_returns_empty_changed(tmp_path: Path) -> None:
    detector = DiffDetector(tmp_path)
    result = detector.changed_files_since("abc123")
    assert result == set()


def test_diff_detector_non_git_returns_empty_tracked(tmp_path: Path) -> None:
    detector = DiffDetector(tmp_path)
    result = detector.all_tracked_files()
    assert result == []


def test_diff_detector_non_git_commit_sha_is_none(tmp_path: Path) -> None:
    detector = DiffDetector(tmp_path)
    assert detector.current_commit_sha() is None


@pytest.mark.skipif(
    not _git_available(), reason="git not available in test environment"
)
def test_diff_detector_git_repo(tmp_path: Path) -> None:
    import subprocess

    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "test@test.com"],
        cwd=tmp_path, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "config", "user.name", "Test"],
        cwd=tmp_path, check=True, capture_output=True
    )

    (tmp_path / "file.py").write_text("x = 1\n")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "init"],
        cwd=tmp_path, check=True, capture_output=True
    )

    detector = DiffDetector(tmp_path)
    assert detector.is_git_repo
    sha = detector.current_commit_sha()
    assert sha is not None and len(sha) == 40


