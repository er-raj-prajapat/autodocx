"""JavaScript / TypeScript parser — regex-based extraction of symbols."""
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

# ---------------------------------------------------------------------------
# Regex patterns
# ---------------------------------------------------------------------------

# ES6 export / named function declaration
_RE_FUNCTION = re.compile(
    r"(?:export\s+(?:default\s+)?)?(?P<async>async\s+)?function\s*\*?\s*(?P<name>\w+)\s*\((?P<params>[^)]*)\)",
    re.MULTILINE,
)

# Arrow function assigned to const/let/var
_RE_ARROW = re.compile(
    r"(?:export\s+)?(?:const|let|var)\s+(?P<name>\w+)\s*=\s*(?P<async>async\s+)?\(?[^)]*\)?\s*=>",
    re.MULTILINE,
)

# Class declaration
_RE_CLASS = re.compile(
    r"(?:export\s+(?:default\s+)?)?class\s+(?P<name>\w+)(?:\s+extends\s+(?P<base>\w+))?",
    re.MULTILINE,
)

# Class method
_RE_METHOD = re.compile(
    r"^\s+(?P<async>async\s+)?(?P<name>\w+)\s*\((?P<params>[^)]*)\)\s*\{",
    re.MULTILINE,
)

# JSDoc comment block
_RE_JSDOC = re.compile(r"/\*\*(.*?)\*/", re.DOTALL)

# import statements
_RE_IMPORT = re.compile(
    r"^(?:import\s+.*?from\s+['\"].*?['\"]|const\s+.*?=\s+require\s*\(['\"].*?['\"]\))",
    re.MULTILINE,
)


def _parse_params(param_str: str) -> List[ParsedParam]:
    params = []
    for part in param_str.split(","):
        part = part.strip()
        if not part:
            continue
        # Strip TS type annotation  name: Type = default
        name = re.split(r"[=:]", part)[0].strip().lstrip(".")
        if name:
            params.append(ParsedParam(name=name))
    return params


def _extract_jsdoc(content: str, pos: int) -> Optional[str]:
    """Return the JSDoc comment that immediately precedes *pos*, if any."""
    before = content[:pos].rstrip()
    m = _RE_JSDOC.search(before)
    if m and before.endswith(m.group(0).rstrip()):
        return m.group(1).strip()
    return None


@register_parser("javascript")
@register_parser("typescript")
class JavaScriptParser(BaseParser):
    def parse(self, file_path: Path, content: str) -> ParsedModule:
        language = (
            "typescript" if file_path.suffix in {".ts", ".tsx"} else "javascript"
        )
        module = ParsedModule(
            file_path=file_path,
            language=language,
            raw_content=content,
        )

        # Imports
        module.imports = _RE_IMPORT.findall(content)

        # Top-level functions
        for m in _RE_FUNCTION.finditer(content):
            params = _parse_params(m.group("params") or "")
            is_async = bool(m.group("async"))
            name = m.group("name")
            sig = f"{'async ' if is_async else ''}function {name}({m.group('params') or ''})"
            module.functions.append(
                ParsedFunction(
                    name=name,
                    signature=sig,
                    params=params,
                    is_async=is_async,
                    docstring=_extract_jsdoc(content, m.start()),
                    line_start=content[: m.start()].count("\n") + 1,
                )
            )

        for m in _RE_ARROW.finditer(content):
            name = m.group("name")
            is_async = bool(m.group("async"))
            sig = f"{'async ' if is_async else ''}const {name} = (...) =>"
            module.functions.append(
                ParsedFunction(
                    name=name,
                    signature=sig,
                    is_async=is_async,
                    docstring=_extract_jsdoc(content, m.start()),
                    line_start=content[: m.start()].count("\n") + 1,
                )
            )

        # Classes
        for cm in _RE_CLASS.finditer(content):
            name = cm.group("name")
            base = cm.group("base")
            methods: List[ParsedFunction] = []
            # Find the class body (crude: scan lines between class header and
            # next top-level closing brace)
            class_start = cm.end()
            for mm in _RE_METHOD.finditer(content, class_start):
                mname = mm.group("name")
                if mname in {"if", "for", "while", "switch", "catch"}:
                    continue
                params = _parse_params(mm.group("params") or "")
                is_async = bool(mm.group("async"))
                sig = f"{'async ' if is_async else ''}{mname}({mm.group('params') or ''})"
                methods.append(
                    ParsedFunction(
                        name=mname,
                        signature=sig,
                        params=params,
                        is_async=is_async,
                        line_start=content[: mm.start()].count("\n") + 1,
                    )
                )
                if len(methods) > 30:
                    break

            module.classes.append(
                ParsedClass(
                    name=name,
                    bases=[base] if base else [],
                    methods=methods,
                    line_start=content[: cm.start()].count("\n") + 1,
                )
            )

        return module
