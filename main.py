"""
main.py  —  Hackathon Intelligence Agent CLI
=============================================

MODES
-----
--scrape    Scrape KnowaFest / Unstop / Devfolio and extract contact info
--url       Process a single URL
--text      Process raw text directly
--batch     Process a file of URLs (one per line)

EXAMPLES
--------
# Scrape all three platforms (20 hackathons each)
python main.py --scrape

# Scrape only KnowaFest and Unstop
python main.py --scrape --platforms knowafest unstop

# Scrape with higher limit
python main.py --scrape --max 50 --output results.json

# Single URL
python main.py --url "https://devfolio.co/hackathons/example"

# Raw text
python main.py --text "HackFest 2025. Contact: info@hack.com  9876543210"

# Batch file
python main.py --batch urls.txt

# Use Groq instead of Ollama
#   Set LLM_BACKEND=groq and GROQ_API_KEY=... in .env, then:
python main.py --scrape

# Use a specific Ollama model
python main.py --scrape --model llama3

PREREQUISITES (Windows)
-----------------------
  Ollama (default):
    1. Install from https://ollama.com/download
    2. Open Command Prompt: ollama pull llama3
    3. Ollama starts automatically; or run: ollama serve

  Groq (cloud alternative, free):
    1. Sign up at https://console.groq.com
    2. Create a free API key
    3. In .env set:  LLM_BACKEND=groq  and  GROQ_API_KEY=gsk_...

  Python packages:
    pip install -r requirements.txt

  Google Chrome (for Unstop / Devfolio scraping):
    Download from https://www.google.com/chrome/
"""

import argparse
import json
import sys
import os

# ── Make project root importable regardless of where script is run from ───────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rich.console import Console
from rich.table   import Table
from rich.panel   import Panel
from rich.text    import Text
from rich         import box

from config.settings import OUTPUT_DIR, PLATFORM_URLS
from utils.logger    import get_logger

console = Console()
log     = get_logger("main")


# ─── Display helpers ──────────────────────────────────────────────────────────

def print_banner() -> None:
    lines = (
        "[bold white]Hackathon Intelligence Agent[/bold white]\n"
        "[dim]KnowaFest  •  Unstop  •  Devfolio[/dim]\n"
        "[dim]Powered by Ollama (local) or Groq (cloud)[/dim]"
    )
    console.print(Panel(lines, border_style="bright_blue", padding=(1, 6)))
    console.print()


def print_result(d: dict, title: str = "Result") -> None:
    conf  = d.get("confidence", 0.0)
    color = "green" if conf >= 0.75 else ("yellow" if conf >= 0.4 else "red")

    tbl = Table(box=box.ROUNDED, show_header=False, padding=(0, 1), expand=False)
    tbl.add_column("Field", style="bold cyan",  min_width=20)
    tbl.add_column("Value", style="white",      min_width=45)

    def v(val): return str(val) if val else "[dim]not found[/dim]"

    tbl.add_row("Platform",       v(d.get("platform")))
    tbl.add_row("Hackathon Name", v(d.get("name")))
    tbl.add_row("Organizer",      v(d.get("organizer")))
    tbl.add_row("Email",          v(d.get("email")))
    tbl.add_row("Phone",          v(d.get("phone")))
    tbl.add_row("URL",            v(d.get("url", "")[:70]))
    tbl.add_row("─" * 20,         "─" * 45)
    tbl.add_row("Source",         v(d.get("source")))
    tbl.add_row("Confidence",     f"[{color}]{conf:.0%}[/{color}]")
    tbl.add_row("Strategies",     v(", ".join(d.get("strategies_tried", []))))
    tbl.add_row("Cycles",         v(d.get("cycle_count")))

    console.print(Panel(tbl, title=f"[bold]{title}[/bold]", border_style="blue"))
    console.print()


def print_scrape_summary(results: list) -> None:
    """Print a compact table for all scrape results."""
    tbl = Table(
        title="[bold]Scrape Results[/bold]",
        box=box.SIMPLE_HEAD,
        show_lines=True,
        expand=True,
    )
    tbl.add_column("Platform", style="bright_blue", width=11)
    tbl.add_column("Name",     style="white",       max_width=28)
    tbl.add_column("Email",    style="green",       max_width=30)
    tbl.add_column("Phone",    style="yellow",      max_width=14)
    tbl.add_column("Conf",     style="magenta",     width=6)
    tbl.add_column("URL",      style="dim",         max_width=35, no_wrap=True)

    for r in results:
        conf  = r.get("confidence", 0)
        color = "green" if conf >= 0.75 else ("yellow" if conf >= 0.4 else "red")
        tbl.add_row(
            r.get("platform", "")[:11],
            r.get("name",     "") or "—",
            r.get("email",    "") or "—",
            r.get("phone",    "") or "—",
            f"[{color}]{conf:.0%}[/{color}]",
            (r.get("url", "") or "")[:35],
        )

    console.print()
    console.print(tbl)

    total   = len(results)
    found   = sum(1 for r in results if r.get("email") or r.get("phone"))
    console.print(
        f"\n[bold]Summary:[/bold] {total} hackathons  |  "
        f"[green]{found} with contact info[/green]  |  "
        f"[red]{total - found} without[/red]"
    )
    console.print()


# ─── Argument parser ──────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python main.py",
        description="Hackathon Intelligence Agent — extract contact info from hackathon platforms.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--scrape",
        action="store_true",
        help="Scrape KnowaFest, Unstop, and Devfolio for hackathon contact info.",
    )
    mode.add_argument(
        "--url",
        type=str,
        metavar="URL",
        help="Process a single hackathon page URL.",
    )
    mode.add_argument(
        "--text",
        type=str,
        metavar="TEXT",
        help="Process raw text directly (no HTTP fetch).",
    )
    mode.add_argument(
        "--batch",
        type=str,
        metavar="FILE",
        help="Path to a .txt file with one URL per line.",
    )

    # Scrape-mode options
    parser.add_argument(
        "--platforms",
        nargs="+",
        choices=["knowafest", "unstop", "devfolio"],
        default=["knowafest", "unstop", "devfolio"],
        help="Which platforms to scrape (default: all three).",
    )
    parser.add_argument(
        "--max",
        type=int,
        default=20,
        metavar="N",
        help="Max hackathons per platform in scrape mode (default: 20).",
    )

    # General options
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        metavar="FILE",
        help="Save results to this JSON file (default: output/hackathons.json).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=3,
        metavar="N",
        help="Parallel workers for --batch mode (default: 3).",
    )
    parser.add_argument(
        "--image",
        type=str,
        default=None,
        metavar="FILE",
        help="Optional poster image path for OCR in --url mode.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        metavar="MODEL",
        help="Override Ollama model name (e.g. llama3, mistral, phi3).",
    )
    parser.add_argument(
        "--ollama-url",
        type=str,
        default=None,
        metavar="URL",
        help="Override Ollama server URL (default: http://localhost:11434).",
    )
    parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Show the Chrome browser window during scraping (debug mode).",
    )

    return parser


def apply_overrides(args: argparse.Namespace) -> None:
    """Patch settings module with any CLI overrides before importing clients."""
    import config.settings as s

    if args.model:
        s.OLLAMA_MODEL = args.model
        log.info("Ollama model overridden → %s", args.model)

    if getattr(args, "ollama_url", None):
        s.OLLAMA_BASE_URL = args.ollama_url
        log.info("Ollama URL overridden → %s", args.ollama_url)

    if getattr(args, "no_headless", False):
        s.SELENIUM_HEADLESS = False
        log.info("Selenium headless disabled (browser window will open)")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args   = parser.parse_args()

    print_banner()
    apply_overrides(args)

    # ── SCRAPE mode ────────────────────────────────────────────────────────────
    if args.scrape:
        console.print(
            f"[bold blue]Scrape mode[/bold blue] — "
            f"platforms: [cyan]{', '.join(args.platforms)}[/cyan]  "
            f"max per platform: [cyan]{args.max}[/cyan]"
        )
        console.print()

        try:
            from agent.platform_runner import PlatformRunner
        except RuntimeError as exc:
            console.print(f"[bold red]Startup Error:[/bold red]{exc}")
            sys.exit(1)

        try:
            runner  = PlatformRunner()
        except RuntimeError as exc:
            console.print(f"[bold red]LLM Error:[/bold red]{exc}")
            sys.exit(1)

        results = runner.run(
            platforms        = args.platforms,
            max_per_platform = args.max,
        )

        if not results:
            console.print("[yellow]No results returned.[/yellow]")
            return

        print_scrape_summary(results)

        json_out = args.output or str(OUTPUT_DIR / "hackathons.json")
        csv_out  = json_out.replace(".json", ".csv")
        runner.save(results, json_path=json_out, csv_path=csv_out)

        console.print(f"[green]JSON saved →[/green] {json_out}")
        console.print(f"[green]CSV  saved →[/green] {csv_out}")

    # ── SINGLE URL mode ────────────────────────────────────────────────────────
    elif args.url:
        console.print(f"[bold blue]URL mode:[/bold blue] {args.url}")

        try:
            from agent.pipeline import HackathonPipeline
            pipeline = HackathonPipeline()
        except RuntimeError as exc:
            console.print(f"[bold red]Startup Error:[/bold red]{exc}")
            sys.exit(1)

        result = pipeline.run_from_url(args.url, image_path=args.image)
        d      = result.to_dict()
        d["platform"] = "single_url"
        d["url"]      = args.url
        print_result(d)

        if args.output:
            _write_json([d], args.output)

    # ── RAW TEXT mode ──────────────────────────────────────────────────────────
    elif args.text:
        console.print("[bold blue]Text mode[/bold blue]")

        try:
            from agent.pipeline import HackathonPipeline
            pipeline = HackathonPipeline()
        except RuntimeError as exc:
            console.print(f"[bold red]Startup Error:[/bold red]{exc}")
            sys.exit(1)

        result = pipeline.run_from_data(page_text=args.text, image_path=args.image)
        d      = result.to_dict()
        d["platform"] = "raw_text"
        d["url"]      = ""
        print_result(d)

        if args.output:
            _write_json([d], args.output)

    # ── BATCH mode ─────────────────────────────────────────────────────────────
    elif args.batch:
        if not os.path.isfile(args.batch):
            console.print(f"[bold red]File not found:[/bold red] {args.batch}")
            sys.exit(1)

        with open(args.batch, encoding="utf-8") as f:
            urls = [
                ln.strip() for ln in f
                if ln.strip() and not ln.strip().startswith("#")
            ]

        if not urls:
            console.print("[yellow]No URLs found in file.[/yellow]")
            sys.exit(0)

        console.print(
            f"[bold blue]Batch mode:[/bold blue] "
            f"{len(urls)} URLs  |  workers={args.workers}"
        )

        try:
            from agent.llm_client import LLMClient
            LLMClient()   # validate connection once before spawning workers
        except RuntimeError as exc:
            console.print(f"[bold red]LLM Error:[/bold red]{exc}")
            sys.exit(1)

        from agent.batch_processor import BatchProcessor
        bp      = BatchProcessor(max_workers=args.workers)
        results = bp.process_urls(urls)

        # Add platform field
        for r in results:
            r.setdefault("platform", "batch_url")

        print_scrape_summary(results)

        out_json = args.output or str(OUTPUT_DIR / "batch_results.json")
        out_csv  = out_json.replace(".json", ".csv")
        bp.save_json(results, filename=os.path.basename(out_json))
        bp.save_csv(results,  filename=os.path.basename(out_csv))
        console.print(f"[green]Saved →[/green] {out_json}")
        console.print(f"[green]Saved →[/green] {out_csv}")


def _write_json(data: list, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    console.print(f"[green]Saved →[/green] {path}")


if __name__ == "__main__":
    main()
