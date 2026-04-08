"""Rust source parser — regex-based extraction of functions, structs, and impls."""
from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional

from .base import (
    BaseParser,
    ParsedClass,
    ParsedFunction,
    ParsedModule,
    ParsedParam,
    register_parser,
)

_RE_USE = re.compile(r'^use\s+[^;]+;', re.MULTILINE)
_RE_FN = re.compile(
    r'^(?P<vis>pub(?:\([^)]+\))?\s+)?(?P<async>async\s+)?fn\s+(?P<name>\w+)'
    r'(?:<[^>]+>)?\s*\((?P<params>[^)]*)\)(?:\s*->\s*(?P<ret>[^{]+))?\s*(?:where[^{]+)?\{',
    re.MULTILINE,
)
_RE_STRUCT = re.compile(
    r'^(?:pub(?:\([^)]+\))?\s+)?struct\s+(?P<name>\w+)', re.MULTILINE
)
_RE_ENUM = re.compile(
    r'^(?:pub(?:\([^)]+\))?\s+)?enum\s+(?P<name>\w+)', re.MULTILINE
)
_RE_IMPL = re.compile(
    r'^impl(?:<[^>]+>)?\s+(?:(?P<trait>\w+)\s+for\s+)?(?P<type>\w+)', re.MULTILINE
)
_RE_DOC = re.compile(r'((?:^\s*///[^\n]*\n)+)', re.MULTILINE)


def _doc_before(content: str, pos: int) -> Optional[str]:
    before = content[:pos]
    m = _RE_DOC.search(before)
    if m and before.rstrip().endswith(m.group(0).rstrip()):
        lines = [l.strip().lstrip("/").strip() for l in m.group(0).splitlines()]
        return " ".join(l for l in lines if l)
    return None


def _parse_rust_params(params_str: str) -> List[ParsedParam]:
    params = []
    for part in params_str.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            name, _, type_hint = part.partition(":")
            params.append(ParsedParam(name=name.strip(), type_hint=type_hint.strip()))
        else:
            params.append(ParsedParam(name=part))
    return params


@register_parser("rust")
class RustParser(BaseParser):
    def parse(self, file_path: Path, content: str) -> ParsedModule:
        module = ParsedModule(file_path=file_path, language="rust", raw_content=content)

        module.imports = _RE_USE.findall(content)

        # Structs and enums
        for m in _RE_STRUCT.finditer(content):
            module.classes.append(
                ParsedClass(
                    name=m.group("name"),
                    docstring=_doc_before(content, m.start()),
                    line_start=content[: m.start()].count("\n") + 1,
                )
            )
        for m in _RE_ENUM.finditer(content):
            module.classes.append(
                ParsedClass(
                    name=m.group("name") + " (enum)",
                    docstring=_doc_before(content, m.start()),
                    line_start=content[: m.start()].count("\n") + 1,
                )
            )

        # Functions
        for m in _RE_FN.finditer(content):
            name = m.group("name")
            is_async = bool(m.group("async"))
            params_str = m.group("params") or ""
            ret = (m.group("ret") or "").strip()
            params = _parse_rust_params(params_str)
            pub = (m.group("vis") or "").strip()
            sig = f"{pub} {'async ' if is_async else ''}fn {name}({params_str}){' -> ' + ret if ret else ''}".strip()

            module.functions.append(
                ParsedFunction(
                    name=name,
                    signature=sig,
                    params=params,
                    is_async=is_async,
                    return_type=ret or None,
                    docstring=_doc_before(content, m.start()),
                    line_start=content[: m.start()].count("\n") + 1,
                )
            )

        # Attach methods from impl blocks to their struct classes
        for im in _RE_IMPL.finditer(content):
            type_name = im.group("type")
            for cls in module.classes:
                if cls.name == type_name or cls.name == type_name + " (enum)":
                    # Find functions defined after this impl start
                    impl_start = im.end()
                    for fn in list(module.functions):
                        if fn.line_start > content[: impl_start].count("\n") + 1:
                            cls.methods.append(fn)
                            module.functions.remove(fn)
                            if len(cls.methods) > 30:
                                break
                    break

        return module
