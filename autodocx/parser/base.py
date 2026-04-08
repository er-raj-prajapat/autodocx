"""Shared data-structures and the language-parser registry."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Type


@dataclass
class ParsedParam:
    name: str
    type_hint: Optional[str] = None
    default: Optional[str] = None


@dataclass
class ParsedFunction:
    name: str
    signature: str
    docstring: Optional[str] = None
    params: List[ParsedParam] = field(default_factory=list)
    return_type: Optional[str] = None
    decorators: List[str] = field(default_factory=list)
    is_async: bool = False
    line_start: int = 0
    line_end: int = 0
    body_preview: str = ""  # first few lines of the body


@dataclass
class ParsedClass:
    name: str
    docstring: Optional[str] = None
    bases: List[str] = field(default_factory=list)
    methods: List[ParsedFunction] = field(default_factory=list)
    decorators: List[str] = field(default_factory=list)
    line_start: int = 0
    line_end: int = 0


@dataclass
class ParsedModule:
    """Language-agnostic representation of a parsed source file."""

    file_path: Path
    language: str
    module_docstring: Optional[str] = None
    imports: List[str] = field(default_factory=list)
    functions: List[ParsedFunction] = field(default_factory=list)
    classes: List[ParsedClass] = field(default_factory=list)
    raw_content: str = ""

    @property
    def summary_context(self) -> str:
        """Return a compact textual summary suitable for LLM prompts."""
        lines: List[str] = [f"# File: {self.file_path}", f"Language: {self.language}"]
        if self.module_docstring:
            lines.append(f"\nModule docstring:\n{self.module_docstring}")
        if self.imports:
            lines.append("\nImports:\n" + "\n".join(self.imports[:20]))
        if self.functions:
            lines.append("\nTop-level functions:")
            for fn in self.functions:
                lines.append(f"  - {fn.signature}")
        if self.classes:
            lines.append("\nClasses:")
            for cls in self.classes:
                method_names = ", ".join(m.name for m in cls.methods)
                lines.append(f"  - {cls.name}({', '.join(cls.bases)}): [{method_names}]")
        return "\n".join(lines)


class BaseParser(ABC):
    """Abstract base for all language-specific parsers."""

    @abstractmethod
    def parse(self, file_path: Path, content: str) -> ParsedModule:
        """Parse *content* of *file_path* and return a :class:`ParsedModule`."""


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

_REGISTRY: Dict[str, Type[BaseParser]] = {}


def register_parser(language: str):
    """Class decorator that registers a parser for *language*."""

    def decorator(cls: Type[BaseParser]) -> Type[BaseParser]:
        _REGISTRY[language] = cls
        return cls

    return decorator


def get_parser(language: str) -> Optional[BaseParser]:
    """Return a parser instance for *language*, or ``None`` if unsupported."""
    cls = _REGISTRY.get(language)
    return cls() if cls else None
