"""
main.py
-------
CLI for scraping and extraction.

Modes:
  --scrape  Scrape platforms and run extraction pipeline
  --url     Process a single URL
  --text    Process raw text
  --batch   Process URLs from a file
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from config.settings import DEFAULT_SCRAPE_MAX, OUTPUT_DIR
from utils.logger import get_logger

console = Console()
log = get_logger("main")


def print_banner() -> None:
    body = (
        "[bold white]Hackathon Intelligence Agent[/bold white]\n"
        "[dim]KnowaFest  •  Unstop  •  Devfolio[/dim]\n"
        "[dim]Tamil Nadu / Chennai focused scraping[/dim]"
    )
    console.print(Panel(body, border_style="bright_blue", padding=(1, 4)))
    console.print()


def print_result(data: dict, title: str = "Result") -> None:
    conf = data.get("confidence", 0.0)
    color = "green" if conf >= 0.75 else ("yellow" if conf >= 0.4 else "red")

    table = Table(box=box.ROUNDED, show_header=False, padding=(0, 1), expand=False)
    table.add_column("Field", style="bold cyan", min_width=20)
    table.add_column("Value", style="white", min_width=45)

    def v(value):
        return str(value) if value else "[dim]not found[/dim]"

    table.add_row("Platform", v(data.get("platform")))
    table.add_row("Hackathon Name", v(data.get("name")))
    table.add_row("Organizer", v(data.get("organizer")))
    table.add_row("Email", v(data.get("email")))
    table.add_row("Phone", v(data.get("phone")))
    table.add_row("URL", v((data.get("url") or "")[:70]))
    table.add_row("Source", v(data.get("source")))
    table.add_row("Confidence", f"[{color}]{conf:.0%}[/{color}]")
    table.add_row("Strategies", v(", ".join(data.get("strategies_tried", []))))
    table.add_row("Cycles", v(data.get("cycle_count")))

    console.print(Panel(table, title=f"[bold]{title}[/bold]", border_style="blue"))


def print_scrape_summary(results: list[dict]) -> None:
    table = Table(title="[bold]Scrape Results[/bold]", box=box.SIMPLE_HEAD, show_lines=True, expand=True)
    table.add_column("Platform", style="bright_blue", width=11)
    table.add_column("Name", style="white", max_width=28)
    table.add_column("Email", style="green", max_width=30)
    table.add_column("Phone", style="yellow", max_width=14)
    table.add_column("Conf", style="magenta", width=6)
    table.add_column("URL", style="dim", max_width=35, no_wrap=True)

    for row in results:
        conf = row.get("confidence", 0)
        color = "green" if conf >= 0.75 else ("yellow" if conf >= 0.4 else "red")
        table.add_row(
            str(row.get("platform", ""))[:11],
            row.get("name", "") or "-",
            row.get("email", "") or "-",
            row.get("phone", "") or "-",
            f"[{color}]{conf:.0%}[/{color}]",
            (row.get("url", "") or "")[:35],
        )

    console.print()
    console.print(table)
    total = len(results)
    with_contact = sum(1 for r in results if r.get("email") or r.get("phone"))
    console.print(
        f"\n[bold]Summary:[/bold] {total} hackathons | "
        f"[green]{with_contact} with contact info[/green] | "
        f"[red]{total - with_contact} without[/red]"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python main.py",
        description="Hackathon Intelligence Agent CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--scrape", action="store_true", help="Scrape Tamil Nadu/Chennai hackathons from platforms")
    mode.add_argument("--url", type=str, metavar="URL", help="Process single hackathon URL")
    mode.add_argument("--text", type=str, metavar="TEXT", help="Process raw text")
    mode.add_argument("--batch", type=str, metavar="FILE", help="Path to txt file with one URL per line")

    parser.add_argument(
        "--platforms",
        nargs="+",
        choices=["knowafest", "unstop", "devfolio"],
        default=["knowafest", "unstop", "devfolio"],
        help="Platforms in scrape mode",
    )
    parser.add_argument(
        "--max",
        type=int,
        default=DEFAULT_SCRAPE_MAX,
        metavar="N",
        help="Max Tamil Nadu hackathons per platform (default: 100)",
    )
    parser.add_argument("--output", type=str, default=None, metavar="FILE", help="Output JSON path")
    parser.add_argument("--workers", type=int, default=3, metavar="N", help="Workers for batch mode")
    parser.add_argument("--image", type=str, default=None, metavar="FILE", help="Optional OCR image in URL/text mode")
    parser.add_argument("--model", type=str, default=None, metavar="MODEL", help="Override Ollama model")
    parser.add_argument("--ollama-url", type=str, default=None, metavar="URL", help="Override Ollama URL")
    parser.add_argument("--no-headless", action="store_true", help="Disable Selenium headless mode")
    return parser


def apply_overrides(args: argparse.Namespace) -> None:
    import config.settings as settings

    if args.model:
        settings.OLLAMA_MODEL = args.model
        log.info("Ollama model overridden -> %s", args.model)

    if args.ollama_url:
        settings.OLLAMA_BASE_URL = args.ollama_url
        log.info("Ollama URL overridden -> %s", args.ollama_url)

    if args.no_headless:
        settings.SELENIUM_HEADLESS = False
        log.info("Headless browser disabled")


def write_json(data: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    console.print(f"[green]Saved ->[/green] {path}")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    print_banner()
    apply_overrides(args)

    if args.scrape:
        console.print(
            f"[bold blue]Scrape mode[/bold blue] - platforms: [cyan]{', '.join(args.platforms)}[/cyan] "
            f"max per platform: [cyan]{args.max}[/cyan]"
        )
        from agent.platform_runner import PlatformRunner

        runner = PlatformRunner()
        results = runner.run(platforms=args.platforms, max_per_platform=args.max)
        if not results:
            console.print("[yellow]No Tamil Nadu hackathons found.[/yellow]")
            return

        print_scrape_summary(results)
        json_out = args.output or str(OUTPUT_DIR / "hackathons.json")
        csv_out = json_out.replace(".json", ".csv")
        runner.save(results, json_path=json_out, csv_path=csv_out)
        console.print(f"[green]JSON saved ->[/green] {json_out}")
        console.print(f"[green]CSV saved  ->[/green] {csv_out}")
        return

    if args.url:
        from agent.pipeline import HackathonPipeline

        pipeline = HackathonPipeline()
        result = pipeline.run_from_url(args.url, image_path=args.image)
        row = result.to_dict()
        row["platform"] = "single_url"
        row["url"] = args.url
        print_result(row)
        if args.output:
            write_json([row], args.output)
        return

    if args.text:
        from agent.pipeline import HackathonPipeline

        pipeline = HackathonPipeline()
        result = pipeline.run_from_data(page_text=args.text, image_path=args.image)
        row = result.to_dict()
        row["platform"] = "raw_text"
        row["url"] = ""
        print_result(row)
        if args.output:
            write_json([row], args.output)
        return

    if not os.path.isfile(args.batch):
        console.print(f"[bold red]File not found:[/bold red] {args.batch}")
        sys.exit(1)

    with open(args.batch, encoding="utf-8") as fh:
        urls = [ln.strip() for ln in fh if ln.strip() and not ln.strip().startswith("#")]

    if not urls:
        console.print("[yellow]No URLs found in file.[/yellow]")
        return

    from agent.batch_processor import BatchProcessor

    bp = BatchProcessor(max_workers=args.workers)
    results = bp.process_urls(urls)
    for row in results:
        row.setdefault("platform", "batch_url")

    print_scrape_summary(results)
    out_json = args.output or str(OUTPUT_DIR / "batch_results.json")
    out_csv = out_json.replace(".json", ".csv")
    bp.save_json(results, filename=os.path.basename(out_json))
    bp.save_csv(results, filename=os.path.basename(out_csv))
    console.print(f"[green]Saved ->[/green] {out_json}")
    console.print(f"[green]Saved ->[/green] {out_csv}")


if __name__ == "__main__":
    main()
