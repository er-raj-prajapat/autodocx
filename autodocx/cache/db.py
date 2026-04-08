"""SQLite-backed cache for generated documentation and token usage."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional


_SCHEMA = """
CREATE TABLE IF NOT EXISTS doc_cache (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    file_path     TEXT    NOT NULL,
    file_hash     TEXT    NOT NULL,
    language      TEXT    NOT NULL,
    documentation TEXT    NOT NULL,
    tokens_used   INTEGER NOT NULL DEFAULT 0,
    generated_at  TEXT    NOT NULL,
    UNIQUE(file_path, file_hash)
);

CREATE TABLE IF NOT EXISTS run_metadata (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at      TEXT NOT NULL,
    commit_sha  TEXT,
    total_files INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_doc_cache_path ON doc_cache(file_path);
CREATE INDEX IF NOT EXISTS idx_doc_cache_hash ON doc_cache(file_hash);
"""


def _file_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8", errors="ignore")).hexdigest()


class DocCache:
    """Lightweight SQLite cache for documentation output."""

    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # ------------------------------------------------------------------
    # Core cache operations
    # ------------------------------------------------------------------

    def get(self, file_path: str, content: str) -> Optional[str]:
        """Return cached documentation for *file_path* if content hash matches."""
        fh = _file_hash(content)
        row = self._conn.execute(
            "SELECT documentation FROM doc_cache WHERE file_path = ? AND file_hash = ?",
            (file_path, fh),
        ).fetchone()
        return row["documentation"] if row else None

    def set(
        self,
        file_path: str,
        content: str,
        language: str,
        documentation: str,
        tokens_used: int = 0,
    ) -> None:
        """Store or replace documentation for *file_path*."""
        fh = _file_hash(content)
        now = datetime.utcnow().isoformat()
        self._conn.execute(
            """
            INSERT INTO doc_cache (file_path, file_hash, language, documentation, tokens_used, generated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(file_path, file_hash) DO UPDATE SET
                documentation = excluded.documentation,
                tokens_used   = excluded.tokens_used,
                generated_at  = excluded.generated_at
            """,
            (file_path, fh, language, documentation, tokens_used, now),
        )
        self._conn.commit()

    def invalidate(self, file_path: str) -> None:
        """Remove all cached entries for *file_path*."""
        self._conn.execute("DELETE FROM doc_cache WHERE file_path = ?", (file_path,))
        self._conn.commit()

    def is_cached(self, file_path: str, content: str) -> bool:
        return self.get(file_path, content) is not None

    # ------------------------------------------------------------------
    # Run metadata
    # ------------------------------------------------------------------

    def record_run(
        self,
        total_files: int,
        total_tokens: int,
        commit_sha: Optional[str] = None,
    ) -> None:
        self._conn.execute(
            "INSERT INTO run_metadata (run_at, commit_sha, total_files, total_tokens) VALUES (?, ?, ?, ?)",
            (datetime.utcnow().isoformat(), commit_sha, total_files, total_tokens),
        )
        self._conn.commit()

    def last_run_commit(self) -> Optional[str]:
        """Return the git commit SHA recorded during the last successful run."""
        row = self._conn.execute(
            "SELECT commit_sha FROM run_metadata ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return row["commit_sha"] if row else None

    def stats(self) -> dict:
        row = self._conn.execute(
            "SELECT COUNT(*) AS files, COALESCE(SUM(tokens_used), 0) AS tokens FROM doc_cache"
        ).fetchone()
        return {"cached_files": row["files"], "total_tokens": row["tokens"]}

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "DocCache":
        return self

    def __exit__(self, *_) -> None:
        self.close()
