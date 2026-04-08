"""Configuration management for autodocx."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
}

IGNORE_DIRS: set[str] = {
    ".git", ".svn", ".hg",
    "node_modules", "vendor", ".venv", "venv", "env",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "dist", "build", "target", ".next", ".nuxt",
    "coverage", ".coverage", "htmlcov", ".autodocx",
}


@dataclass
class LLMConfig:
    """LLM provider configuration."""

    provider: str = "openai"
    model: str = "gpt-4o-mini"
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    max_tokens: int = 4096
    temperature: float = 0.1

    def __post_init__(self) -> None:
        if self.provider == "openai" and self.api_key is None:
            self.api_key = os.getenv("OPENAI_API_KEY")
        elif self.provider == "anthropic" and self.api_key is None:
            self.api_key = os.getenv("ANTHROPIC_API_KEY")
        elif self.provider == "ollama":
            self.base_url = self.base_url or os.getenv(
                "OLLAMA_BASE_URL", "http://localhost:11434"
            )
            self.api_key = "ollama"

    @property
    def litellm_model(self) -> str:
        """Return the litellm-compatible model identifier."""
        if self.provider == "ollama":
            return f"ollama/{self.model}"
        if self.provider == "anthropic":
            return f"anthropic/{self.model}"
        return self.model

    @classmethod
    def from_env(cls) -> "LLMConfig":
        provider = os.getenv("AUTODOCX_PROVIDER", "openai")
        model_defaults: dict[str, str] = {
            "openai": "gpt-4o-mini",
            "anthropic": "claude-3-haiku-20240307",
            "ollama": "llama3",
        }
        model = os.getenv(
            "AUTODOCX_MODEL", model_defaults.get(provider, "gpt-4o-mini")
        )
        return cls(provider=provider, model=model)


@dataclass
class AutodocxConfig:
    """Global runtime configuration."""

    repo_path: Path = field(default_factory=lambda: Path("."))
    output_dir: Path = field(default_factory=lambda: Path("docs"))
    output_format: str = "markdown"  # markdown | mkdocs | docusaurus
    llm: LLMConfig = field(default_factory=LLMConfig.from_env)
    max_file_tokens: int = 6000
    cache_db_path: Optional[Path] = None
    no_cache: bool = False
    incremental: bool = False
    include_private: bool = False

    def __post_init__(self) -> None:
        self.repo_path = Path(self.repo_path).resolve()
        self.output_dir = Path(self.output_dir)
        if not self.output_dir.is_absolute():
            self.output_dir = self.repo_path / self.output_dir
        if self.cache_db_path is None:
            self.cache_db_path = self.repo_path / ".autodocx" / "cache.db"

    @classmethod
    def from_env(cls, repo_path: str = ".") -> "AutodocxConfig":
        return cls(
            repo_path=Path(repo_path),
            output_dir=Path(os.getenv("AUTODOCX_OUTPUT_DIR", "docs")),
            output_format=os.getenv("AUTODOCX_FORMAT", "markdown"),
            llm=LLMConfig.from_env(),
        )
