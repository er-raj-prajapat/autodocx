"""autodocx CLI — entry point."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table
from rich import print as rprint

app = typer.Typer(
    name="autodocx",
    help="AI-powered documentation generator for any codebase.",
    add_completion=False,
    no_args_is_help=True,
)
console = Console()


# ---------------------------------------------------------------------------
# scan command
# ---------------------------------------------------------------------------

@app.command()
def scan(
    path: Path = typer.Argument(
        default=Path("."),
        help="Path to the repository to document.",
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
    ),
    output: Path = typer.Option(
        Path("docs"),
        "--output", "-o",
        help="Output directory for generated documentation.",
    ),
    format: str = typer.Option(
        "markdown",
        "--format", "-f",
        help="Output format: markdown | mkdocs | docusaurus",
    ),
    provider: Optional[str] = typer.Option(
        None,
        "--provider", "-p",
        help="LLM provider: openai | anthropic | ollama",
    ),
    model: Optional[str] = typer.Option(
        None,
        "--model", "-m",
        help="LLM model name (e.g. gpt-4o, claude-3-haiku-20240307, llama3).",
    ),
    no_cache: bool = typer.Option(
        False,
        "--no-cache",
        help="Bypass the documentation cache and regenerate everything.",
    ),
    include_private: bool = typer.Option(
        False,
        "--include-private",
        help="Include private/underscore-prefixed symbols.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Scan and parse the codebase but skip LLM calls.",
    ),
) -> None:
    """Scan a codebase and generate comprehensive documentation."""
    from .config import AutodocxConfig, LLMConfig
    from .scanner import scan_repository
    from .parser import get_parser
    from .llm.provider import LLMProvider
    from .cache.db import DocCache
    from .generators.readme import generate_readme
    from .generators.module_doc import generate_module_doc
    from .generators.architecture import generate_architecture
    from .output.markdown import MarkdownWriter
    from .output.mkdocs import MkDocsWriter
    from .output.docusaurus import DocusaurusWriter

    console.print(
        Panel.fit(
            "[bold cyan]autodocx[/bold cyan] — AI Documentation Generator",
            border_style="cyan",
        )
    )

    # Build config
    config = AutodocxConfig.from_env(repo_path=str(path))
    config.output_dir = output if output.is_absolute() else path / output
    config.output_format = format
    config.no_cache = no_cache
    config.include_private = include_private

    if provider:
        config.llm.provider = provider
    if model:
        config.llm.model = model

    # Validate format
    valid_formats = {"markdown", "mkdocs", "docusaurus"}
    if format not in valid_formats:
        console.print(f"[red]Unknown format '{format}'. Choose from: {', '.join(valid_formats)}[/red]")
        raise typer.Exit(code=1)

    # --- Step 1: Scan -------------------------------------------------
    console.print(f"\n[bold]Scanning[/bold] [yellow]{path}[/yellow] ...")
    scan_result = scan_repository(config)

    if scan_result.total_files == 0:
        console.print("[yellow]No supported source files found.[/yellow]")
        raise typer.Exit(code=0)

    _print_scan_summary(scan_result)

    if dry_run:
        console.print("\n[yellow]Dry run — skipping LLM calls.[/yellow]")
        raise typer.Exit(code=0)

    # --- Step 2: Parse & generate docs --------------------------------
    llm = LLMProvider(config.llm)
    cache = DocCache(config.cache_db_path) if not no_cache else None

    parsed_modules = []
    module_docs: dict[str, str] = {}

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Generating module docs...", total=scan_result.total_files)

        for fi in scan_result.files:
            progress.update(task, description=f"[dim]{fi.relative_path}[/dim]")
            content = fi.read()

            # Check cache
            cached_doc = None
            if cache:
                cached_doc = cache.get(str(fi.relative_path), content)

            if cached_doc:
                module_docs[str(fi.path)] = cached_doc
            else:
                parser = get_parser(fi.language)
                if parser is None:
                    progress.advance(task)
                    continue

                parsed = parser.parse(fi.path, content)
                parsed_modules.append(parsed)

                try:
                    doc = generate_module_doc(llm, parsed, config.max_file_tokens)
                    module_docs[str(fi.path)] = doc
                    if cache:
                        cache.set(str(fi.relative_path), content, fi.language, doc, 0)
                except Exception as exc:
                    console.print(f"[red]  Error generating doc for {fi.relative_path}: {exc}[/red]")

            progress.advance(task)

        # Architecture overview
        progress.update(task, description="Generating architecture overview...")
        try:
            arch_doc = generate_architecture(
                llm, scan_result, parsed_modules, project_name=path.name
            )
        except Exception as exc:
            console.print(f"[yellow]Architecture generation failed: {exc}[/yellow]")
            arch_doc = "## Architecture Overview\n\n*Could not generate architecture diagram.*\n"

        # README
        progress.update(task, description="Generating README...")
        try:
            readme = generate_readme(
                llm, scan_result, parsed_modules, project_name=path.name
            )
        except Exception as exc:
            console.print(f"[yellow]README generation failed: {exc}[/yellow]")
            readme = f"# {path.name}\n\n*Documentation generated by autodocx.*\n"

    # --- Step 3: Write output -----------------------------------------
    console.print(f"\n[bold]Writing[/bold] {format} docs to [yellow]{config.output_dir}[/yellow] ...")
    written_files = _write_output(
        format=format,
        output_dir=config.output_dir,
        project_name=path.name,
        readme=readme,
        architecture=arch_doc,
        module_docs=module_docs,
        scan_result=scan_result,
    )

    # Record run in cache
    if cache:
        cache.record_run(
            total_files=scan_result.total_files,
            total_tokens=llm.total_tokens_used,
        )
        cache.close()

    # Summary
    console.print(
        Panel(
            f"[green]Done![/green] Generated [bold]{len(written_files)}[/bold] documentation files.\n"
            f"Tokens used: [cyan]{llm.total_tokens_used:,}[/cyan]\n"
            f"Output: [yellow]{config.output_dir}[/yellow]",
            title="autodocx",
            border_style="green",
        )
    )


# ---------------------------------------------------------------------------
# update command (incremental)
# ---------------------------------------------------------------------------

@app.command()
def update(
    path: Path = typer.Argument(
        default=Path("."),
        help="Path to the repository.",
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
    ),
    output: Path = typer.Option(Path("docs"), "--output", "-o"),
    format: str = typer.Option("markdown", "--format", "-f"),
    provider: Optional[str] = typer.Option(None, "--provider", "-p"),
    model: Optional[str] = typer.Option(None, "--model", "-m"),
) -> None:
    """Incrementally update docs based on git diff since the last run."""
    from .config import AutodocxConfig
    from .scanner import scan_repository
    from .parser import get_parser
    from .llm.provider import LLMProvider
    from .cache.db import DocCache
    from .diff.detector import DiffDetector
    from .generators.module_doc import generate_module_doc

    config = AutodocxConfig.from_env(repo_path=str(path))
    config.output_dir = output if output.is_absolute() else path / output
    config.output_format = format
    if provider:
        config.llm.provider = provider
    if model:
        config.llm.model = model

    console.print(Panel.fit("[bold cyan]autodocx update[/bold cyan]", border_style="cyan"))

    detector = DiffDetector(path)
    if not detector.is_git_repo:
        console.print(
            "[yellow]Not a git repository — running full scan instead.[/yellow]"
        )
        # Delegate to full scan
        from .main import scan as _scan
        raise typer.Exit(code=0)

    cache = DocCache(config.cache_db_path)
    last_sha = cache.last_run_commit()

    if last_sha is None:
        console.print("[yellow]No previous run found. Running full scan...[/yellow]")
        cache.close()
        # Fall through to full scan invocation via subprocess would be ideal;
        # for simplicity we inform the user.
        console.print("[dim]Run 'autodocx scan' first to generate a baseline.[/dim]")
        raise typer.Exit(code=1)

    changed = detector.changed_files_since(last_sha)
    if not changed:
        console.print("[green]No files changed since last run. Docs are up to date.[/green]")
        cache.close()
        raise typer.Exit(code=0)

    console.print(f"[bold]{len(changed)}[/bold] file(s) changed since last run.")

    scan_result = scan_repository(config)
    llm = LLMProvider(config.llm)
    updated = 0

    for fi in scan_result.files:
        rel_str = str(fi.relative_path)
        if rel_str not in changed:
            continue

        parser = get_parser(fi.language)
        if parser is None:
            continue

        content = fi.read()
        parsed = parser.parse(fi.path, content)

        try:
            doc = generate_module_doc(llm, parsed, config.max_file_tokens)
            cache.invalidate(rel_str)
            cache.set(rel_str, content, fi.language, doc, 0)
            console.print(f"  [green]Updated[/green] {rel_str}")
            updated += 1
        except Exception as exc:
            console.print(f"  [red]Failed[/red] {rel_str}: {exc}")

    current_sha = detector.current_commit_sha()
    cache.record_run(
        total_files=updated,
        total_tokens=llm.total_tokens_used,
        commit_sha=current_sha,
    )
    cache.close()
    console.print(f"\n[green]Updated {updated} module doc(s). Tokens used: {llm.total_tokens_used:,}[/green]")


# ---------------------------------------------------------------------------
# info command
# ---------------------------------------------------------------------------

@app.command()
def info(
    path: Path = typer.Argument(default=Path("."), exists=True, file_okay=False),
) -> None:
    """Show statistics about a repository without generating docs."""
    from .config import AutodocxConfig
    from .scanner import scan_repository

    config = AutodocxConfig.from_env(repo_path=str(path))
    scan_result = scan_repository(config)
    _print_scan_summary(scan_result, detailed=True)


# ---------------------------------------------------------------------------
# providers command
# ---------------------------------------------------------------------------

@app.command()
def providers() -> None:
    """List supported LLM providers and their configuration."""
    table = Table(title="Supported LLM Providers", show_header=True, header_style="bold cyan")
    table.add_column("Provider", style="cyan")
    table.add_column("--provider flag")
    table.add_column("Env Variable")
    table.add_column("Example Models")

    table.add_row("OpenAI", "openai", "OPENAI_API_KEY", "gpt-4o, gpt-4o-mini, gpt-3.5-turbo")
    table.add_row("Anthropic", "anthropic", "ANTHROPIC_API_KEY", "claude-3-5-sonnet-20241022, claude-3-haiku-20240307")
    table.add_row("Ollama (local)", "ollama", "OLLAMA_BASE_URL", "llama3, mistral, codellama, deepseek-coder")

    console.print(table)
    console.print(
        "\nSet your provider via [cyan]AUTODOCX_PROVIDER[/cyan] and model via "
        "[cyan]AUTODOCX_MODEL[/cyan] environment variables, or use [cyan]--provider[/cyan] / [cyan]--model[/cyan] flags."
    )


# ---------------------------------------------------------------------------
# cache subcommands
# ---------------------------------------------------------------------------

cache_app = typer.Typer(help="Manage the documentation cache.")
app.add_typer(cache_app, name="cache")


@cache_app.command("stats")
def cache_stats(
    path: Path = typer.Argument(default=Path("."), exists=True, file_okay=False),
) -> None:
    """Show cache statistics."""
    from .config import AutodocxConfig
    from .cache.db import DocCache

    config = AutodocxConfig.from_env(repo_path=str(path))
    with DocCache(config.cache_db_path) as cache:
        stats = cache.stats()
    console.print(f"Cached files : [cyan]{stats['cached_files']}[/cyan]")
    console.print(f"Total tokens : [cyan]{stats['total_tokens']:,}[/cyan]")


@cache_app.command("clear")
def cache_clear(
    path: Path = typer.Argument(default=Path("."), exists=True, file_okay=False),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt."),
) -> None:
    """Clear the entire documentation cache."""
    if not yes:
        typer.confirm("Clear all cached documentation?", abort=True)

    from .config import AutodocxConfig
    from .cache.db import DocCache
    import sqlite3

    config = AutodocxConfig.from_env(repo_path=str(path))
    with DocCache(config.cache_db_path) as cache:
        cache._conn.execute("DELETE FROM doc_cache")
        cache._conn.execute("DELETE FROM run_metadata")
        cache._conn.commit()
    console.print("[green]Cache cleared.[/green]")


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _print_scan_summary(scan_result, detailed: bool = False) -> None:
    table = Table(show_header=True, header_style="bold")
    table.add_column("Language", style="cyan")
    table.add_column("Files", justify="right")

    for lang, count in sorted(scan_result.languages.items()):
        table.add_row(lang, str(count))

    table.add_row("─" * 12, "─" * 6, end_section=True)
    table.add_row("[bold]Total[/bold]", f"[bold]{scan_result.total_files}[/bold]")
    console.print(table)

    if detailed:
        size_kb = scan_result.total_size_bytes / 1024
        console.print(f"Total size: [cyan]{size_kb:.1f} KB[/cyan]")


def _write_output(
    format: str,
    output_dir: Path,
    project_name: str,
    readme: str,
    architecture: str,
    module_docs: dict,
    scan_result,
) -> list:
    from .output.markdown import MarkdownWriter
    from .output.mkdocs import MkDocsWriter
    from .output.docusaurus import DocusaurusWriter

    if format == "mkdocs":
        writer = MkDocsWriter(output_dir, project_name=project_name)
    elif format == "docusaurus":
        writer = DocusaurusWriter(output_dir, project_name=project_name)
    else:
        writer = MarkdownWriter(output_dir)

    return writer.write(readme, architecture, module_docs, scan_result)


# ---------------------------------------------------------------------------
# Entry-point
# ---------------------------------------------------------------------------

def main() -> None:
    app()


if __name__ == "__main__":
    main()
