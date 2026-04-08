# autodocx

> AI-powered CLI that scans any codebase and auto-generates comprehensive, up-to-date documentation.

## Overview

**autodocx** eliminates documentation debt by scanning your repository and using Large Language Models to produce human-quality documentation — README files, per-module summaries, function/class docstrings, architecture diagrams, and dependency maps.

It supports incremental updates via git diff detection, so you only pay for what changed. Plug it into CI/CD to keep docs in sync with every merge to `main`.

## Features

- **Full README generation** — project overview, setup instructions, usage examples, API reference
- **Per-module documentation** — semantic analysis of every source file via LLM
- **Architecture diagrams** — Mermaid `graph TD` diagram of module relationships
- **Incremental updates** — detect git diff since last run, regenerate only changed sections
- **Multi-backend LLM support** — OpenAI, Anthropic, and Ollama (local/offline) via [litellm](https://github.com/BerriAI/litellm)
- **Multiple output formats** — plain Markdown, [MkDocs](https://www.mkdocs.org/), and [Docusaurus](https://docusaurus.io/)
- **Token-budget management** — intelligent chunking to stay within context limits
- **SQLite cache** — avoid redundant LLM calls; track token usage over time
- **Language support** — Python, JavaScript/TypeScript, Go, Rust (extensible)

## Requirements

- Python 3.9+
- An LLM API key (OpenAI / Anthropic) **or** a running [Ollama](https://ollama.com/) instance for offline use

## Installation

```bash
# From PyPI (once published)
pip install autodocx

# From source
git clone https://github.com/er-raj-prajapat/autodocx.git
cd autodocx
pip install -e .
```

Configure your LLM credentials:

```bash
cp .env.example .env
# Edit .env and set OPENAI_API_KEY (or ANTHROPIC_API_KEY / OLLAMA_BASE_URL)
```

## Usage

### Generate full documentation

```bash
# Scan the current directory, output to ./docs (Markdown)
autodocx scan .

# Specify a different repo path and output directory
autodocx scan /path/to/my-project --output ./my-docs

# Use Anthropic Claude instead of OpenAI
autodocx scan . --provider anthropic --model claude-3-5-sonnet-20241022

# Use a local Ollama model (no API key needed)
autodocx scan . --provider ollama --model codellama

# Generate MkDocs-ready documentation
autodocx scan . --format mkdocs

# Generate Docusaurus-compatible documentation
autodocx scan . --format docusaurus

# Skip cache and regenerate everything
autodocx scan . --no-cache

# Dry run — parse only, no LLM calls
autodocx scan . --dry-run
```

### Incremental update (git diff mode)

```bash
# Only regenerate docs for files that changed since last run
autodocx update .
```

### Repository info (no LLM calls)

```bash
autodocx info .
```

### Cache management

```bash
autodocx cache stats   # Show cache statistics
autodocx cache clear   # Clear the cache
```

### List supported providers

```bash
autodocx providers
```

## Project Structure

```
autodocx/
├── autodocx/
│   ├── main.py            # Typer CLI entry point (scan, update, info, cache, providers)
│   ├── config.py          # LLMConfig + AutodocxConfig dataclasses
│   ├── scanner.py         # Repository file walker
│   ├── parser/            # Language-specific AST / regex parsers
│   │   ├── base.py        # ParsedModule, ParsedFunction, ParsedClass + registry
│   │   ├── python_parser.py
│   │   ├── js_parser.py
│   │   ├── go_parser.py
│   │   └── rust_parser.py
│   ├── llm/
│   │   ├── provider.py    # litellm-based LLM abstraction
│   │   └── prompts.py     # Prompt templates for each generation task
│   ├── generators/
│   │   ├── readme.py      # Full README generator
│   │   ├── module_doc.py  # Per-module documentation generator
│   │   └── architecture.py # Mermaid architecture diagram generator
│   ├── output/
│   │   ├── markdown.py    # Plain Markdown writer
│   │   ├── mkdocs.py      # MkDocs layout writer
│   │   └── docusaurus.py  # Docusaurus layout writer
│   ├── cache/
│   │   └── db.py          # SQLite cache (file hash → documentation)
│   ├── diff/
│   │   └── detector.py    # Git diff detection via GitPython
│   └── utils/
│       ├── tokens.py      # tiktoken-based token counting
│       └── chunker.py     # Intelligent code chunker
├── tests/
│   ├── test_scanner.py
│   ├── test_parser.py
│   ├── test_cache.py
│   └── test_diff.py
├── pyproject.toml
└── .env.example
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `AUTODOCX_PROVIDER` | `openai` | LLM provider: `openai`, `anthropic`, `ollama` |
| `AUTODOCX_MODEL` | `gpt-4o-mini` | Model name for the chosen provider |
| `OPENAI_API_KEY` | — | OpenAI API key |
| `ANTHROPIC_API_KEY` | — | Anthropic API key |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `AUTODOCX_OUTPUT_DIR` | `docs` | Default output directory |
| `AUTODOCX_FORMAT` | `markdown` | Default output format |

## CI/CD Integration

Add autodocx to your GitHub Actions workflow to auto-update docs on every merge to `main`:

```yaml
name: Update Docs
on:
  push:
    branches: [main]

jobs:
  docs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0   # needed for git diff detection

      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - run: pip install autodocx

      - run: autodocx update .
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}

      - uses: stefanzweifel/git-auto-commit-action@v5
        with:
          commit_message: "docs: auto-update via autodocx"
```

## How It Works

1. **Scan** — walk the repository, collect all `.py`, `.js`, `.ts`, `.go`, `.rs` files
2. **Parse** — extract functions, classes, imports using language-specific parsers (Python `ast`, regex for others)
3. **Chunk** — split large files into token-budget-sized pieces using tiktoken
4. **Cache check** — skip files whose content hash matches a previous run
5. **LLM generation** — send structured prompts to the configured LLM; receive Markdown docs
6. **Aggregate** — combine module docs into README + architecture overview
7. **Write** — output in the chosen format (Markdown / MkDocs / Docusaurus)

## Extending autodocx

### Adding a new language parser

```python
# autodocx/parser/my_lang_parser.py
from .base import BaseParser, ParsedModule, register_parser
from pathlib import Path

@register_parser("mylang")
class MyLangParser(BaseParser):
    def parse(self, file_path: Path, content: str) -> ParsedModule:
        module = ParsedModule(file_path=file_path, language="mylang", raw_content=content)
        # ... extract functions / classes ...
        return module
```

Then add the file extension to `SUPPORTED_EXTENSIONS` in `config.py` and import the parser in `parser/__init__.py`.

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/my-feature`
3. Install dev dependencies: `pip install -e ".[dev]"`
4. Run tests: `pytest`
5. Submit a pull request

## License

MIT © 2024 autodocx contributors
