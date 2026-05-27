from __future__ import annotations

from pathlib import Path
from typing import Annotated, Optional

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

from doc2mcp import __version__

load_dotenv()

console = Console()
err_console = Console(stderr=True)

app = typer.Typer(
    name="doc2mcp",
    help="Generate MCP servers from API documentation.",
    add_completion=False,
    invoke_without_command=True,
)


@app.callback()
def _default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        console.print(ctx.get_help())
        raise typer.Exit()


@app.command()
def generate(
    source: Annotated[str, typer.Argument(help="OpenAPI file/URL or HTML docs URL")],
    output: Annotated[
        Path, typer.Option("--output", "-o", help="Output directory")
    ] = Path("./mcp-server"),
    name: Annotated[
        Optional[str], typer.Option("--name", "-n", help="MCP server name")
    ] = None,
    mode: Annotated[
        Optional[str], typer.Option("--mode", "-m", help="Parser mode: openapi | html (auto-detect by default)")
    ] = None,
    llm_key: Annotated[
        Optional[str], typer.Option("--llm-key", help="DeepSeek API key (overrides DEEPSEEK_API_KEY env var)")
    ] = None,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Print parsed endpoints without generating files")
    ] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
):
    """Generate a TypeScript MCP server from an OpenAPI spec or HTML docs."""
    from doc2mcp.generators import typescript

    console.print(f"[bold cyan]doc2mcp[/] v{__version__}")

    resolved_mode = mode or _detect_mode(source)
    console.print(f"Mode: [yellow]{resolved_mode}[/]  |  Source: [green]{source}[/]")

    try:
        if resolved_mode == "openapi":
            from doc2mcp.parsers import openapi
            spec = openapi.parse(source)
        else:
            from doc2mcp.parsers import html as html_parser
            console.print("[dim]Fetching and analysing docs via DeepSeek...[/]")
            spec = html_parser.parse(source, api_key=llm_key)
    except Exception as e:
        err_console.print(f"[bold red]Parse error:[/] {e}")
        raise typer.Exit(1)

    if verbose or dry_run:
        _print_spec_summary(spec)

    if dry_run:
        console.print("\n[yellow]--dry-run: no files written.[/]")
        return

    out_path = typescript.generate(spec, output, server_name=name)
    console.print(f"\n[bold green]Done![/] MCP server → [cyan]{out_path}[/]")
    console.print(f"  Tools generated: [bold]{len(spec.endpoints)}[/]")
    console.print("\nNext steps:")
    console.print(f"  cd {out_path}")
    console.print("  npm install && npm run build")


@app.command()
def version():
    """Print version."""
    console.print(f"doc2mcp v{__version__}")


def _detect_mode(source: str) -> str:
    low = source.lower()
    if any(low.endswith(ext) for ext in (".json", ".yaml", ".yml")):
        return "openapi"
    if "openapi" in low or "swagger" in low:
        return "openapi"
    return "html"


def _print_spec_summary(spec) -> None:
    console.print(f"\n[bold]{spec.title}[/] v{spec.version}")
    if spec.description:
        console.print(spec.description[:120])
    console.print(f"Base URL: [cyan]{spec.base_url}[/]")
    console.print(f"Auth: [yellow]{spec.auth.value}[/]")

    table = Table(title=f"Endpoints ({len(spec.endpoints)})", show_lines=False)
    table.add_column("Tool", style="cyan")
    table.add_column("Method", style="yellow")
    table.add_column("Path")
    table.add_column("Params", justify="right")

    for ep in spec.endpoints:
        table.add_row(ep.name, ep.method, ep.path, str(len(ep.params)))

    console.print(table)
