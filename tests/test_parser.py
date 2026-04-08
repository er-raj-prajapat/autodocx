"""Tests for language-specific parsers."""
from __future__ import annotations

from pathlib import Path

import pytest

from autodocx.parser import get_parser
from autodocx.parser.base import ParsedModule


# ---------------------------------------------------------------------------
# Python parser
# ---------------------------------------------------------------------------

_PYTHON_CODE = '''\
"""A sample module."""

import os
from pathlib import Path


def greet(name: str, loud: bool = False) -> str:
    """Return a greeting string."""
    msg = f"Hello, {name}!"
    return msg.upper() if loud else msg


async def fetch(url: str) -> bytes:
    """Fetch data from URL asynchronously."""
    ...


class Animal:
    """Base animal class."""

    def __init__(self, name: str) -> None:
        self.name = name

    def speak(self) -> str:
        raise NotImplementedError
'''


def test_python_parser_module_docstring() -> None:
    parser = get_parser("python")
    assert parser is not None
    mod = parser.parse(Path("sample.py"), _PYTHON_CODE)
    assert mod.module_docstring == "A sample module."


def test_python_parser_imports() -> None:
    parser = get_parser("python")
    mod = parser.parse(Path("sample.py"), _PYTHON_CODE)
    assert any("os" in imp for imp in mod.imports)
    assert any("Path" in imp for imp in mod.imports)


def test_python_parser_functions() -> None:
    parser = get_parser("python")
    mod = parser.parse(Path("sample.py"), _PYTHON_CODE)
    func_names = [f.name for f in mod.functions]
    assert "greet" in func_names
    assert "fetch" in func_names


def test_python_parser_async_function() -> None:
    parser = get_parser("python")
    mod = parser.parse(Path("sample.py"), _PYTHON_CODE)
    fetch = next(f for f in mod.functions if f.name == "fetch")
    assert fetch.is_async is True


def test_python_parser_function_params() -> None:
    parser = get_parser("python")
    mod = parser.parse(Path("sample.py"), _PYTHON_CODE)
    greet = next(f for f in mod.functions if f.name == "greet")
    param_names = [p.name for p in greet.params]
    assert "name" in param_names
    assert "loud" in param_names


def test_python_parser_class() -> None:
    parser = get_parser("python")
    mod = parser.parse(Path("sample.py"), _PYTHON_CODE)
    assert len(mod.classes) == 1
    cls = mod.classes[0]
    assert cls.name == "Animal"
    assert cls.docstring == "Base animal class."


def test_python_parser_class_methods() -> None:
    parser = get_parser("python")
    mod = parser.parse(Path("sample.py"), _PYTHON_CODE)
    cls = mod.classes[0]
    method_names = [m.name for m in cls.methods]
    assert "__init__" in method_names
    assert "speak" in method_names


def test_python_parser_syntax_error() -> None:
    parser = get_parser("python")
    mod = parser.parse(Path("bad.py"), "def (broken syntax!!!")
    # Should return an empty module without raising
    assert isinstance(mod, ParsedModule)
    assert mod.functions == []


# ---------------------------------------------------------------------------
# JavaScript parser
# ---------------------------------------------------------------------------

_JS_CODE = """\
import { readFile } from 'fs';
const path = require('path');

/**
 * Greet a user.
 */
async function greet(name, loud) {
    return loud ? name.toUpperCase() : name;
}

const helper = async (x) => x * 2;

class Animal {
    constructor(name) {
        this.name = name;
    }

    speak() {
        throw new Error('not implemented');
    }
}
"""


def test_js_parser_functions() -> None:
    parser = get_parser("javascript")
    assert parser is not None
    mod = parser.parse(Path("app.js"), _JS_CODE)
    func_names = [f.name for f in mod.functions]
    assert "greet" in func_names


def test_js_parser_async_function() -> None:
    parser = get_parser("javascript")
    mod = parser.parse(Path("app.js"), _JS_CODE)
    greet = next((f for f in mod.functions if f.name == "greet"), None)
    assert greet is not None
    assert greet.is_async is True


def test_js_parser_class() -> None:
    parser = get_parser("javascript")
    mod = parser.parse(Path("app.js"), _JS_CODE)
    class_names = [c.name for c in mod.classes]
    assert "Animal" in class_names


# ---------------------------------------------------------------------------
# Go parser
# ---------------------------------------------------------------------------

_GO_CODE = """\
package main

import (
    "fmt"
    "os"
)

// Greet returns a greeting for name.
func Greet(name string) string {
    return fmt.Sprintf("Hello, %s!", name)
}

type Server struct {
    Host string
    Port int
}

// Start starts the server.
func (s *Server) Start() error {
    return nil
}
"""


def test_go_parser_function() -> None:
    parser = get_parser("go")
    assert parser is not None
    mod = parser.parse(Path("main.go"), _GO_CODE)
    func_names = [f.name for f in mod.functions]
    assert "Greet" in func_names


def test_go_parser_struct() -> None:
    parser = get_parser("go")
    mod = parser.parse(Path("main.go"), _GO_CODE)
    class_names = [c.name for c in mod.classes]
    assert "Server" in class_names


def test_go_parser_imports() -> None:
    parser = get_parser("go")
    mod = parser.parse(Path("main.go"), _GO_CODE)
    assert len(mod.imports) >= 2


# ---------------------------------------------------------------------------
# Rust parser
# ---------------------------------------------------------------------------

_RUST_CODE = """\
use std::fmt;
use std::io::Error;

/// Add two integers.
pub fn add(a: i32, b: i32) -> i32 {
    a + b
}

/// An animal struct.
pub struct Animal {
    pub name: String,
}

impl Animal {
    pub fn new(name: &str) -> Self {
        Self { name: name.to_string() }
    }
}
"""


def test_rust_parser_function() -> None:
    parser = get_parser("rust")
    assert parser is not None
    mod = parser.parse(Path("lib.rs"), _RUST_CODE)
    func_names = [f.name for f in mod.functions]
    assert "add" in func_names


def test_rust_parser_struct() -> None:
    parser = get_parser("rust")
    mod = parser.parse(Path("lib.rs"), _RUST_CODE)
    class_names = [c.name for c in mod.classes]
    assert "Animal" in class_names


def test_rust_parser_imports() -> None:
    parser = get_parser("rust")
    mod = parser.parse(Path("lib.rs"), _RUST_CODE)
    assert len(mod.imports) >= 2


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

def test_get_parser_returns_none_for_unknown() -> None:
    assert get_parser("cobol") is None


def test_get_parser_typescript() -> None:
    parser = get_parser("typescript")
    assert parser is not None


def test_summary_context() -> None:
    parser = get_parser("python")
    mod = parser.parse(Path("sample.py"), _PYTHON_CODE)
    summary = mod.summary_context
    assert "sample.py" in summary
    assert "python" in summary.lower()
