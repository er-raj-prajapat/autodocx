"""Go source parser — regex-based extraction of functions, types, and methods."""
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

_RE_IMPORT_BLOCK = re.compile(r'import\s*\((.*?)\)', re.DOTALL)
_RE_IMPORT_SINGLE = re.compile(r'import\s+"([^"]+)"')
_RE_FUNC = re.compile(
    r'^func\s+(?:\((?P<recv>[^)]+)\)\s+)?(?P<name>\w+)\s*\((?P<params>[^)]*)\)'
    r'(?:\s*(?P<ret>[^\{]+))?\s*\{',
    re.MULTILINE,
)
_RE_STRUCT = re.compile(r'^type\s+(?P<name>\w+)\s+struct\s*\{', re.MULTILINE)
_RE_INTERFACE = re.compile(r'^type\s+(?P<name>\w+)\s+interface\s*\{', re.MULTILINE)
_RE_DOC_COMMENT = re.compile(r'((?:^//[^\n]*\n)+)', re.MULTILINE)


def _doc_before(content: str, pos: int) -> Optional[str]:
    before = content[:pos]
    m = _RE_DOC_COMMENT.search(before)
    if m and before.rstrip().endswith(m.group(0).rstrip()):
        lines = [l.lstrip("/ ").strip() for l in m.group(0).splitlines()]
        return " ".join(l for l in lines if l)
    return None


def _parse_go_params(params_str: str) -> List[ParsedParam]:
    params = []
    for part in params_str.split(","):
        part = part.strip()
        if not part:
            continue
        tokens = part.split()
        if len(tokens) >= 2:
            params.append(ParsedParam(name=tokens[0], type_hint=" ".join(tokens[1:])))
        elif tokens:
            params.append(ParsedParam(name=tokens[0]))
    return params


@register_parser("go")
class GoParser(BaseParser):
    def parse(self, file_path: Path, content: str) -> ParsedModule:
        module = ParsedModule(file_path=file_path, language="go", raw_content=content)

        # Imports
        for m in _RE_IMPORT_BLOCK.finditer(content):
            for imp in re.findall(r'"([^"]+)"', m.group(1)):
                module.imports.append(f'"{imp}"')
        for m in _RE_IMPORT_SINGLE.finditer(content):
            module.imports.append(f'"{m.group(1)}"')

        # Structs / interfaces as "classes"
        for m in _RE_STRUCT.finditer(content):
            module.classes.append(
                ParsedClass(
                    name=m.group("name"),
                    docstring=_doc_before(content, m.start()),
                    line_start=content[: m.start()].count("\n") + 1,
                )
            )
        for m in _RE_INTERFACE.finditer(content):
            module.classes.append(
                ParsedClass(
                    name=m.group("name") + " (interface)",
                    docstring=_doc_before(content, m.start()),
                    line_start=content[: m.start()].count("\n") + 1,
                )
            )

        # Functions and methods
        for m in _RE_FUNC.finditer(content):
            name = m.group("name")
            recv = (m.group("recv") or "").strip()
            params_str = m.group("params") or ""
            ret = (m.group("ret") or "").strip()
            params = _parse_go_params(params_str)

            if recv:
                sig = f"func ({recv}) {name}({params_str}) {ret}".strip()
                # Attach method to matching struct class
                recv_type = recv.split()[-1].lstrip("*")
                attached = False
                for cls in module.classes:
                    if cls.name == recv_type:
                        cls.methods.append(
                            ParsedFunction(
                                name=name,
                                signature=sig,
                                params=params,
                                return_type=ret or None,
                                docstring=_doc_before(content, m.start()),
                                line_start=content[: m.start()].count("\n") + 1,
                            )
                        )
                        attached = True
                        break
                if not attached:
                    module.functions.append(
                        ParsedFunction(
                            name=name,
                            signature=sig,
                            params=params,
                            return_type=ret or None,
                            docstring=_doc_before(content, m.start()),
                            line_start=content[: m.start()].count("\n") + 1,
                        )
                    )
            else:
                sig = f"func {name}({params_str}) {ret}".strip()
                module.functions.append(
                    ParsedFunction(
                        name=name,
                        signature=sig,
                        params=params,
                        return_type=ret or None,
                        docstring=_doc_before(content, m.start()),
                        line_start=content[: m.start()].count("\n") + 1,
                    )
                )

        return module
