"""Git diff detector — identifies which files changed since the last autodocx run."""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Set


class DiffDetector:
    """Detects files changed in the git repository since a given commit."""

    def __init__(self, repo_path: Path) -> None:
        self.repo_path = repo_path
        self._repo = None
        self._available = False
        try:
            import git
            self._repo = git.Repo(str(repo_path), search_parent_directories=True)
            self._available = True
        except Exception:
            pass  # Not a git repo or gitpython not installed

    @property
    def is_git_repo(self) -> bool:
        return self._available and self._repo is not None

    def current_commit_sha(self) -> Optional[str]:
        if not self.is_git_repo:
            return None
        try:
            return self._repo.head.commit.hexsha
        except Exception:
            return None

    def changed_files_since(self, since_sha: str) -> Set[str]:
        """Return the set of file paths (relative to repo root) changed since *since_sha*."""
        if not self.is_git_repo:
            return set()
        try:
            old_commit = self._repo.commit(since_sha)
            current_commit = self._repo.head.commit
            diff = current_commit.diff(old_commit)
            changed: Set[str] = set()
            for d in diff:
                if d.a_path:
                    changed.add(d.a_path)
                if d.b_path:
                    changed.add(d.b_path)
            # Also include unstaged working-tree changes
            for item in self._repo.index.diff(None):
                if item.a_path:
                    changed.add(item.a_path)
            return changed
        except Exception:
            return set()

    def all_tracked_files(self) -> List[str]:
        """Return all files tracked by git."""
        if not self.is_git_repo:
            return []
        try:
            return [item[0] for item in self._repo.index.entries.keys()]
        except Exception:
            return []

    def untracked_files(self) -> List[str]:
        if not self.is_git_repo:
            return []
        try:
            return list(self._repo.untracked_files)
        except Exception:
            return []
