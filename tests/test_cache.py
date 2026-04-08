"""Tests for the SQLite documentation cache."""
from __future__ import annotations

from pathlib import Path

import pytest

from autodocx.cache.db import DocCache


@pytest.fixture()
def cache(tmp_path: Path) -> DocCache:
    db = DocCache(tmp_path / "test_cache.db")
    yield db
    db.close()


def test_cache_set_and_get(cache: DocCache) -> None:
    cache.set("src/foo.py", "def foo(): pass", "python", "## foo\nDoes foo stuff.")
    result = cache.get("src/foo.py", "def foo(): pass")
    assert result == "## foo\nDoes foo stuff."


def test_cache_miss_on_content_change(cache: DocCache) -> None:
    cache.set("src/foo.py", "def foo(): pass", "python", "## foo")
    result = cache.get("src/foo.py", "def foo(): pass\n# changed")
    assert result is None


def test_cache_miss_on_unknown_file(cache: DocCache) -> None:
    result = cache.get("src/bar.py", "def bar(): pass")
    assert result is None


def test_cache_is_cached(cache: DocCache) -> None:
    assert not cache.is_cached("src/baz.py", "x = 1")
    cache.set("src/baz.py", "x = 1", "python", "## baz")
    assert cache.is_cached("src/baz.py", "x = 1")


def test_cache_invalidate(cache: DocCache) -> None:
    cache.set("src/foo.py", "def foo(): pass", "python", "## foo")
    cache.invalidate("src/foo.py")
    assert not cache.is_cached("src/foo.py", "def foo(): pass")


def test_cache_overwrite_same_file_hash(cache: DocCache) -> None:
    cache.set("src/foo.py", "def foo(): pass", "python", "## foo v1")
    cache.set("src/foo.py", "def foo(): pass", "python", "## foo v2")
    result = cache.get("src/foo.py", "def foo(): pass")
    assert result == "## foo v2"


def test_cache_stats(cache: DocCache) -> None:
    cache.set("a.py", "x", "python", "doc a", tokens_used=100)
    cache.set("b.py", "y", "python", "doc b", tokens_used=200)
    stats = cache.stats()
    assert stats["cached_files"] == 2
    assert stats["total_tokens"] == 300


def test_cache_record_and_retrieve_run(cache: DocCache) -> None:
    cache.record_run(total_files=10, total_tokens=5000, commit_sha="abc123")
    sha = cache.last_run_commit()
    assert sha == "abc123"


def test_cache_last_run_none_on_empty(cache: DocCache) -> None:
    assert cache.last_run_commit() is None


def test_cache_context_manager(tmp_path: Path) -> None:
    with DocCache(tmp_path / "ctx.db") as c:
        c.set("x.py", "pass", "python", "doc x")
        assert c.is_cached("x.py", "pass")
    # Connection should be closed; no assertion needed beyond no exception
