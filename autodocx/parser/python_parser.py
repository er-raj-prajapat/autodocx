"""Python source parser using the standard-library ``ast`` module."""
from __future__ import annotations

import ast
import textwrap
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


def _get_docstring(node: ast.AST) -> Optional[str]:
    return ast.get_docstring(node)  # type: ignore[arg-type]


def _annotation_to_str(annotation: Optional[ast.expr]) -> Optional[str]:
    if annotation is None:
        return None
    try:
        return ast.unparse(annotation)
    except Exception:
        return None


def _parse_function(node: ast.AsyncFunctionDef | ast.FunctionDef) -> ParsedFunction:
    params: List[ParsedParam] = []
    args = node.args

    # Build default mapping (positional + keyword-only defaults are right-aligned)
    all_args = args.posonlyargs + args.args + args.kwonlyargs
    # defaults for positional args
    pos_defaults = [None] * (len(args.posonlyargs) + len(args.args) - len(args.defaults)) + list(
        args.defaults
    )
    kw_defaults = list(args.kw_defaults)

    for i, arg in enumerate(args.posonlyargs + args.args):
        default_node = pos_defaults[i] if i < len(pos_defaults) else None
        default_str = ast.unparse(default_node) if default_node else None
        params.append(
            ParsedParam(
                name=arg.arg,
                type_hint=_annotation_to_str(arg.annotation),
                default=default_str,
            )
        )

    for i, arg in enumerate(args.kwonlyargs):
        default_node = kw_defaults[i] if i < len(kw_defaults) else None
        default_str = ast.unparse(default_node) if default_node else None
        params.append(
            ParsedParam(
                name=arg.arg,
                type_hint=_annotation_to_str(arg.annotation),
                default=default_str,
            )
        )

    if args.vararg:
        params.append(ParsedParam(name=f"*{args.vararg.arg}"))
    if args.kwarg:
        params.append(ParsedParam(name=f"**{args.kwarg.arg}"))

    # Build a readable signature string
    param_strs: List[str] = []
    for p in params:
        s = p.name
        if p.type_hint:
            s += f": {p.type_hint}"
        if p.default:
            s += f" = {p.default}"
        param_strs.append(s)

    ret = _annotation_to_str(node.returns)
    ret_str = f" -> {ret}" if ret else ""
    is_async = isinstance(node, ast.AsyncFunctionDef)
    prefix = "async def" if is_async else "def"
    signature = f"{prefix} {node.name}({', '.join(param_strs)}){ret_str}"

    decorators = []
    for dec in node.decorator_list:
        try:
            decorators.append(f"@{ast.unparse(dec)}")
        except Exception:
            pass

    # Grab a short body preview (skip docstring, take up to 5 statements)
    body_stmts = node.body
    if body_stmts and isinstance(body_stmts[0], ast.Expr) and isinstance(
        body_stmts[0].value, ast.Constant
    ):
        body_stmts = body_stmts[1:]
    preview_lines: List[str] = []
    for stmt in body_stmts[:5]:
        try:
            preview_lines.append(ast.unparse(stmt))
        except Exception:
            pass

    return ParsedFunction(
        name=node.name,
        signature=signature,
        docstring=_get_docstring(node),
        params=params,
        return_type=ret,
        decorators=decorators,
        is_async=is_async,
        line_start=node.lineno,
        line_end=node.end_lineno or node.lineno,
        body_preview="\n".join(preview_lines[:5]),
    )


def _parse_class(node: ast.ClassDef) -> ParsedClass:
    bases = []
    for base in node.bases:
        try:
            bases.append(ast.unparse(base))
        except Exception:
            pass

    decorators = []
    for dec in node.decorator_list:
        try:
            decorators.append(f"@{ast.unparse(dec)}")
        except Exception:
            pass

    methods: List[ParsedFunction] = []
    for item in ast.walk(node):
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item != node:
            # Only direct methods (not nested class methods)
            methods.append(_parse_function(item))

    return ParsedClass(
        name=node.name,
        docstring=_get_docstring(node),
        bases=bases,
        methods=methods,
        decorators=decorators,
        line_start=node.lineno,
        line_end=node.end_lineno or node.lineno,
    )


@register_parser("python")
class PythonParser(BaseParser):
    def parse(self, file_path: Path, content: str) -> ParsedModule:
        module = ParsedModule(
            file_path=file_path,
            language="python",
            raw_content=content,
        )
        try:
            tree = ast.parse(content, filename=str(file_path))
        except SyntaxError:
            return module

        module.module_docstring = ast.get_docstring(tree)

        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                try:
                    module.imports.append(ast.unparse(node))
                except Exception:
                    pass
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                module.functions.append(_parse_function(node))
            elif isinstance(node, ast.ClassDef):
                module.classes.append(_parse_class(node))

        return module
