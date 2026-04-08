"""Language parsers for autodocx.

Importing this package registers all built-in parsers via their
``@register_parser`` decorators.
"""
from .base import ParsedClass, ParsedFunction, ParsedModule, ParsedParam, get_parser

# Trigger registration by importing each parser module
from . import python_parser, js_parser, go_parser, rust_parser  # noqa: F401

__all__ = [
    "get_parser",
    "ParsedModule",
    "ParsedFunction",
    "ParsedClass",
    "ParsedParam",
]
