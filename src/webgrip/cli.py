"""CLI interface for WebGrip.

Provides a rich terminal interface for web scraping operations
including fetching, extracting, pipeline processing, and export.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table
from rich.tree import Tree

from . import __version__
from .fetcher import AdaptiveFetcher, StaticFetcher, StealthFetcher
from .pipeline import DataPipeline
from .fingerprint import FingerprintEngine

console = Console()


def _print_banner():
    """Print WebGrip banner."""
    banner = Panel(
        f"[bold cyan]🕷️  WebGrip[/bold cyan] [dim]v{__version__}[/dim]\n"
        "[dim]Lightweight Adaptive Web Scraping Engine[/dim]",
        border_style="cyan",
        padding=(1, 2),
    )
    console.print(banner)


def _save_output(content: str, output: str, fmt: str):
    """Save output to file."""
    if output:
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        console.print(f"[green]✓[/green] Output saved to [cyan]{output}[/cyan]")


@click.group()
@click.version_option(version=__version__, prog_name="webgrip")
def main():
    """🕷️ WebGrip - Lightweight Adaptive Web Scraping Engine"""
    _print_banner()


@main.command()
@click.argument("url")
@click.option("--method", "-m", default="GET", help="HTTP method (GET/POST)")
@click.option("--output", "-o", default="", help="Output file path")
@click.option("--format", "-f", "fmt", default="text",
              type=click.Choice(["text", "json", "html"]), help="Output format")
@click.option("--timeout", "-t", default=30.0, help="Request timeout in seconds")
@click.option("--proxy", "-p", default="", help="Proxy URL")
@click.option("--stealth", "-s", is_flag=True, help="Enable anti-detection mode")
@click.option("--no-delay", is_flag=True, help="Skip request delay")
@click.option("--headers", "-H", multiple=True, help="Extra headers (key:value)")
@click.option("--status", is_flag=True, help="Show only status code")
def fetch(url, method, output, fmt, timeout, proxy, stealth, no_delay, headers, status):
    """Fetch a URL and display the response."""
    extra_headers = {}
    for h in headers:
        if ":" in h:
            k, v = h.split(":", 1)
            extra_headers[k.strip()] = v.strip()

    if stealth:
        fetcher = StealthFetcher(
            timeout=timeout,
            proxies=proxy or None,
        )
    else:
        fetcher = StaticFetcher(
            timeout=timeout,
            proxies=proxy or None,
            headers=extra_headers,
        )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task(f"[cyan]Fetching {url}...", total=None)
        result = fetcher.fetch(
            url,
            method=method,
            extra_headers=extra_headers if stealth else None,
            skip_delay=no_delay,
        )
        progress.update(task, completed=True)

    if status:
        console.print(f"[cyan]{result.status_code}[/cyan]")
        return

    # Display result
    if result.error:
        console.print(f"[red]✗ Error:[/red] {result.error}")
        return

    # Status panel
    status_table = Table(show_header=False, border_style="dim")
    status_table.add_column("Key", style="dim", width=16)
    status_table.add_column("Value")
    status_table.add_row("Status", f"[green]{result.status_code}[/green]")
    status_table.add_row("Time", f"{result.response_time}s")
    status_table.add_row("Size", f"{len(result.text):,} bytes")
    if result.redirected:
        status_table.add_row("Redirected", f"[yellow]{result.final_url}[/yellow]")
    console.print(Panel(status_table, title="Response Info", border_style="green"))

    if fmt == "text":
        if result.soup:
            # Show page title and metadata
            title = result.soup.find("title")
            if title:
                console.print(f"\n[bold]Title:[/bold] {title.get_text(strip=True)}")
            desc = result.soup.find("meta", attrs={"name": "description"})
            if desc and desc.get("content"):
                console.print(f"[bold]Description:[/bold] {desc['content'][:200]}")
            console.print(f"\n[dim]HTML content length: {len(result.html):,} chars[/dim]")
        else:
            console.print(result.text[:2000])
            if len(result.text) > 2000:
                console.print(f"\n[dim]... ({len(result.text):,} chars total)[/dim]")

    elif fmt == "json":
        content = json.dumps({
            "url": result.url,
            "status_code": result.status_code,
            "response_time": result.response_time,
            "headers": result.headers,
            "text_length": len(result.text),
        }, indent=2, ensure_ascii=False)
        console.print(content)
        _save_output(content, output, fmt)

    elif fmt == "html":
        content = result.html
        _save_output(content, output, fmt)
        console.print(f"[dim]HTML saved ({len(content):,} chars)[/dim]")


@main.command()
@click.argument("url")
@click.option("--selector", "-s", required=True, multiple=True,
              help="Field extraction: field_name:css_selector")
@click.option("--container", "-c", default="",
              help="Container CSS selector for repeating elements")
@click.option("--output", "-o", default="", help="Output file path")
@click.option("--format", "-f", "fmt", default="table",
              type=click.Choice(["table", "json", "csv", "markdown", "html"]),
              help="Output format")
@click.option("--stealth", is_flag=True, help="Enable anti-detection mode")
@click.option("--timeout", "-t", default=30.0, help="Request timeout")
@click.option("--proxy", "-p", default="", help="Proxy URL")
@click.option("--limit", "-l", default=0, help="Limit number of results")
@click.option("--label", default="", help="Label for fingerprint storage")
def extract(url, selector, container, output, fmt, stealth, timeout, proxy, limit, label):
    """Extract data from a web page using CSS selectors."""
    # Parse selectors
    selectors = {}
    for s in selector:
        if ":" in s:
            name, sel = s.split(":", 1)
            selectors[name.strip()] = sel.strip()
        else:
            console.print(f"[red]Invalid selector format: {s}[/red]")
            console.print("[dim]Use field_name:css_selector format[/dim]")
            return

    if not selectors:
        console.print("[red]No valid selectors provided[/red]")
        return

    fetcher = AdaptiveFetcher(
        timeout=timeout,
        proxies=proxy or None,
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("[cyan]Fetching page...", total=None)
        result = fetcher.fetch(url, skip_delay=not stealth)
        progress.update(task, description="[cyan]Extracting data...", total=None)

        ext_result = fetcher.extract(
            result, selectors, container, label=label or "extract"
        )
        progress.update(task, completed=True)

    if ext_result.errors:
        for err in ext_result.errors:
            console.print(f"[yellow]⚠ {err}[/yellow]")

    if not ext_result.data:
        console.print("[red]✗ No data extracted[/red]")
        return

    # Apply limit
    if limit > 0:
        ext_result.data = ext_result.data[:limit]

    # Display results
    if fmt == "table":
        table = Table(title=f"Extracted Data ({len(ext_result.data)} items)",
                      border_style="cyan", show_lines=True)
        for key in selectors.keys():
            table.add_column(key, style="white", max_width=50)
        for item in ext_result.data:
            table.add_row(*[str(item.get(k, ""))[:50] for k in selectors.keys()])
        console.print(table)

    elif fmt == "json":
        content = json.dumps(ext_result.data, indent=2, ensure_ascii=False)
        console.print(content)
        _save_output(content, output, fmt)

    elif fmt == "csv":
        pipeline = DataPipeline().input(ext_result.data)
        content = pipeline.to_csv()
        console.print(content)
        _save_output(content, output, fmt)

    elif fmt == "markdown":
        pipeline = DataPipeline().input(ext_result.data)
        content = pipeline.to_markdown_table()
        console.print(content)
        _save_output(content, output, fmt)

    elif fmt == "html":
        pipeline = DataPipeline().input(ext_result.data)
        content = pipeline.to_html_table()
        _save_output(content, output, fmt)
        console.print(f"[green]✓[/green] HTML table saved ({len(content):,} chars)")

    # Show fingerprint info
    if ext_result.fingerprints:
        fp_count = len(ext_result.fingerprints)
        avg_conf = sum(fp.confidence for fp in ext_result.fingerprints) / fp_count
        console.print(f"\n[dim]Element fingerprints: {fp_count} | "
                      f"Avg confidence: {avg_conf:.2f}[/dim]")


@main.command()
@click.argument("url")
@click.option("--output", "-o", default="", help="Output file path")
@click.option("--pattern", "-p", default="", help="URL regex filter pattern")
@click.option("--stealth", is_flag=True, help="Enable anti-detection mode")
@click.option("--timeout", "-t", default=30.0, help="Request timeout")
@click.option("--proxy", "-x", default="", help="Proxy URL")
@click.option("--limit", "-l", default=50, help="Max links to show")
def links(url, output, pattern, stealth, timeout, proxy, limit):
    """Extract all links from a web page."""
    fetcher = AdaptiveFetcher(
        timeout=timeout,
        proxies=proxy or None,
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("[cyan]Fetching page...", total=None)
        result = fetcher.fetch(url, skip_delay=not stealth)
        progress.update(task, description="[cyan]Extracting links...", total=None)
        all_links = fetcher.extract_links(result, pattern=pattern)
        progress.update(task, completed=True)

    if not all_links:
        console.print("[yellow]No links found[/yellow]")
        return

    all_links = all_links[:limit]

    table = Table(title=f"Links ({len(all_links)})", border_style="cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Text", style="white", max_width=40)
    table.add_column("URL", style="cyan", max_width=80)
    for i, link in enumerate(all_links, 1):
        table.add_row(str(i), link["text"][:40], link["absolute_url"][:80])
    console.print(table)

    if output:
        content = json.dumps(all_links, indent=2, ensure_ascii=False)
        _save_output(content, output, "json")


@main.command()
@click.argument("url")
@click.option("--output", "-o", default="", help="Output file path")
@click.option("--stealth", is_flag=True, help="Enable anti-detection mode")
@click.option("--timeout", "-t", default=30.0, help="Request timeout")
def meta(url, output, stealth, timeout):
    """Extract page metadata (title, description, OG tags, etc.)."""
    fetcher = AdaptiveFetcher(timeout=timeout)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("[cyan]Fetching page...", total=None)
        result = fetcher.fetch(url, skip_delay=not stealth)
        progress.update(task, description="[cyan]Extracting metadata...", total=None)
        metadata = fetcher.extract_metadata(result)
        progress.update(task, completed=True)

    if not metadata:
        console.print("[yellow]No metadata found[/yellow]")
        return

    tree = Tree("📄 Page Metadata", guide_style="cyan")
    for key, value in metadata.items():
        if value:
            display_val = value[:100] + ("..." if len(value) > 100 else "")
            tree.add(f"[dim]{key}:[/dim] {display_val}")
    console.print(tree)

    if output:
        content = json.dumps(metadata, indent=2, ensure_ascii=False)
        _save_output(content, output, "json")


@main.command()
@click.argument("input_file", type=click.Path(exists=True))
@click.option("--clean", is_flag=True, help="Clean text fields")
@click.option("--dedup", is_flag=True, help="Deduplicate records")
@click.option("--filter-field", "-f", default="", help="Filter by field name")
@click.option("--filter-pattern", "-p", default="", help="Filter regex pattern")
@click.option("--filter-exclude", is_flag=True, help="Exclude matching items")
@click.option("--rename", "-r", multiple=True, help="Rename fields (old:new)")
@click.option("--sort", "-s", default="", help="Sort by field")
@click.option("--sort-reverse", is_flag=True, help="Sort in reverse order")
@click.option("--limit", "-l", default=0, help="Limit output count")
@click.option("--output", "-o", default="", help="Output file path")
@click.option("--format", "-F", "fmt", default="table",
              type=click.Choice(["table", "json", "csv", "markdown", "html"]),
              help="Output format")
def pipe(input_file, clean, dedup, filter_field, filter_pattern,
         filter_exclude, rename, sort, sort_reverse, limit, output, fmt):
    """Process extracted data through a pipeline."""
    # Load input data
    try:
        with open(input_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            console.print("[red]Input must be a JSON array[/red]")
            return
    except Exception as e:
        console.print(f"[red]Error loading input: {e}[/red]")
        return

    console.print(f"[dim]Loaded {len(data)} records from {input_file}[/dim]")

    # Build pipeline
    pipeline = DataPipeline().input(data)

    if clean:
        pipeline = pipeline.clean_text()

    if dedup:
        pipeline = pipeline.deduplicate()

    if filter_field and filter_pattern:
        pipeline = pipeline.filter_regex(filter_field, filter_pattern, filter_exclude)

    if rename:
        mapping = {}
        for r in rename:
            if ":" in r:
                old, new = r.split(":", 1)
                mapping[old.strip()] = new.strip()
        if mapping:
            pipeline = pipeline.rename_fields(mapping)

    if sort:
        pipeline = pipeline.sort_by(sort, sort_reverse)

    if limit > 0:
        pipeline = pipeline.limit(limit)

    # Execute and output
    if fmt == "table":
        result = pipeline.run()
        if result.data:
            table = Table(title=f"Pipeline Output ({len(result.data)} records)",
                          border_style="cyan")
            for key in result.data[0].keys():
                table.add_column(key, max_width=40)
            for item in result.data:
                table.add_row(*[str(v)[:40] for v in item.values()])
            console.print(table)
        stats = result.stats
        console.print(f"\n[dim]Pipeline stats: {stats}[/dim]")

    elif fmt == "json":
        content = pipeline.to_json()
        console.print(content)
        _save_output(content, output, fmt)

    elif fmt == "csv":
        content = pipeline.to_csv()
        console.print(content)
        _save_output(content, output, fmt)

    elif fmt == "markdown":
        content = pipeline.to_markdown_table()
        console.print(content)
        _save_output(content, output, fmt)

    elif fmt == "html":
        content = pipeline.to_html_table()
        _save_output(content, output, fmt)
        console.print(f"[green]✓[/green] HTML table saved")


@main.command()
def stats():
    """Show WebGrip version and system information."""
    import platform

    info_table = Table(title="WebGrip System Info", border_style="cyan")
    info_table.add_column("Property", style="dim")
    info_table.add_column("Value")

    info_table.add_row("Version", __version__)
    info_table.add_row("Python", platform.python_version())
    info_table.add_row("Platform", platform.platform())
    info_table.add_row("Architecture", platform.machine())

    # Check dependencies
    deps = ["httpx", "bs4", "lxml", "rich", "click"]
    for dep in deps:
        try:
            mod = __import__(dep)
            ver = getattr(mod, "__version__", "installed")
            info_table.add_row(dep, f"[green]{ver}[/green]")
        except ImportError:
            info_table.add_row(dep, "[red]not installed[/red]")

    console.print(info_table)


if __name__ == "__main__":
    main()
