"""Prompt templates for all LLM-based generation tasks."""
from __future__ import annotations

# ---------------------------------------------------------------------------
# System prompt shared across all tasks
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are an expert software documentation writer. Your task is to generate \
clear, accurate, and concise technical documentation from source code. \
Follow these rules:
- Use Markdown formatting.
- Be concise but complete — cover purpose, parameters, return values, and \
  notable behaviour.
- Do NOT invent functionality that isn't present in the code.
- Write in plain English suitable for developers.
- If something is unclear from the code, say so briefly rather than guessing.
"""

# ---------------------------------------------------------------------------
# README generation
# ---------------------------------------------------------------------------

README_PROMPT = """\
Based on the following codebase analysis, generate a comprehensive README.md.

Project name: {project_name}
Languages detected: {languages}

Codebase summary:
{codebase_summary}

The README must contain these sections (in order):
1. # {project_name} — one-line tagline
2. ## Overview — 2–4 sentence description of what the project does
3. ## Features — bullet list of key capabilities inferred from the code
4. ## Requirements — language version, key dependencies
5. ## Installation — step-by-step setup instructions
6. ## Usage — at least one realistic usage example with code block
7. ## Project Structure — annotated directory tree
8. ## API Reference — table or list of public functions/classes with brief descriptions
9. ## Contributing — short contributing guide
10. ## License — placeholder (MIT)

Output only the raw Markdown content.
"""

# ---------------------------------------------------------------------------
# Module-level documentation
# ---------------------------------------------------------------------------

MODULE_DOC_PROMPT = """\
Generate documentation for the following source module.

File: {file_path}
Language: {language}

{module_summary}

Source code:
```{language}
{code_chunk}
```

Write a Markdown section with:
- A H2 heading with the module/file name
- A one-paragraph description of the module's purpose and responsibilities
- A table listing every public function/class with columns: Name | Signature | Description
- Any important notes about side effects, error handling, or usage patterns

Output only the raw Markdown.
"""

# ---------------------------------------------------------------------------
# Function / class docstring generation
# ---------------------------------------------------------------------------

DOCSTRING_PROMPT = """\
Generate a {language} docstring for the following {symbol_type}.

```{language}
{code}
```

Rules:
- Use the idiomatic docstring format for {language} \
  (Google-style for Python, JSDoc for JS/TS, GoDoc for Go, rustdoc for Rust).
- Include: summary line, parameter descriptions, return value description.
- Do NOT wrap the docstring in a code block — output the raw docstring text only.
"""

# ---------------------------------------------------------------------------
# Architecture / Mermaid diagram
# ---------------------------------------------------------------------------

ARCHITECTURE_PROMPT = """\
Based on the following codebase structure, generate an architecture overview.

Project: {project_name}
Languages: {languages}

Module list and their dependencies:
{module_dependency_map}

Produce:
1. A short paragraph (3–5 sentences) describing the high-level architecture.
2. A Mermaid `graph TD` diagram showing the relationships between the main \
   modules/packages. Use meaningful node labels.

Format your response as:

## Architecture Overview

<description paragraph>

```mermaid
graph TD
    ...
```
"""

# ---------------------------------------------------------------------------
# Incremental / diff update
# ---------------------------------------------------------------------------

DIFF_UPDATE_PROMPT = """\
The following files have changed since the last documentation run.

Changed files:
{changed_files}

Existing documentation excerpt:
{existing_doc_excerpt}

Updated source code for changed files:
{updated_code}

Update the documentation to reflect the changes. Output only the revised \
Markdown sections that need updating. Preserve unchanged sections exactly.
"""
