import argparse
import json
from rich.console import Console
from rich.table import Table
from rich import box

from core.git.fetcher import PRFetcher
from core.filters.path_filter import PathFilterConfig

console = Console()


def cmd_compare(args):
    path_filter = PathFilterConfig(
        include_patterns=args.include or [],
        exclude_patterns=args.exclude or [],
    )

    console.print(f"\n[bold cyan]ReleasePilot[/bold cyan] — comparing branches")
    console.print(f"  Base : [yellow]{args.base}[/yellow]")
    console.print(f"  Head : [green]{args.head}[/green]")
    console.print(f"  Repo : {args.gh}\n")

    with console.status("[bold green]Fetching commits and PRs from GitHub..."):
        fetcher = PRFetcher(args.repo, args.gh)
        result = fetcher.compare(args.base, args.head, path_filter)

    if args.json:
        print(result.model_dump_json(indent=2))
        return

    if result.prs:
        table = Table(
            title=f"Included PRs ({len(result.prs)})",
            box=box.ROUNDED,
            show_lines=True,
        )
        table.add_column("PR #", style="cyan", width=6)
        table.add_column("Title", style="white", max_width=40)
        table.add_column("Author", style="magenta", width=15)
        table.add_column("Paths Matched", style="green", max_width=25)
        table.add_column("Flags", style="yellow", width=20)

        for pr in result.prs:
            flags = []
            if pr.is_cherry_pick:
                flags.append("cherry-pick")
            if pr.is_revert:
                flags.append("revert")
            if pr.net_zero_pair:
                flags.append(f"net-zero w/#{pr.net_zero_pair}")

            table.add_row(
                f"#{pr.pr_number}",
                pr.title,
                pr.author,
                "\n".join(pr.paths_matched) or "-",
                "\n".join(flags) or "-",
            )

        console.print(table)
    else:
        console.print("[yellow]No PRs matched the include/exclude filters.[/yellow]")

    if result.flagged_net_zero:
        console.print("\n[bold red]Net-Zero Pairs Detected[/bold red]")
        for a, b in result.flagged_net_zero:
            console.print(f"  PR #{a} <-> PR #{b}")

    if result.excluded_prs:
        console.print(f"\n[dim]Excluded {len(result.excluded_prs)} PRs (path filter)[/dim]")
        for pr in result.excluded_prs:
            console.print(f"  [dim]#{pr.pr_number} - {pr.title}[/dim]")

    console.print(f"\n[bold]Total commits scanned:[/bold] {result.total_commits}")


def main():
    parser = argparse.ArgumentParser(prog="releasepilot", description="ReleasePilot - Release PR analysis")
    subparsers = parser.add_subparsers(dest="command")

    compare_parser = subparsers.add_parser("compare", help="Compare two release branches")
    compare_parser.add_argument("--repo", required=True, help="Local path to cloned repo")
    compare_parser.add_argument("--gh", required=True, help="GitHub repo e.g. /releasepilot-test-repo")
    compare_parser.add_argument("--base", required=True, help="Base (older) release branch")
    compare_parser.add_argument("--head", required=True, help="Head (newer) release branch")
    compare_parser.add_argument("--include", action="append", help="Include path patterns. Repeatable.")
    compare_parser.add_argument("--exclude", action="append", help="Exclude path patterns. Repeatable.")
    compare_parser.add_argument("--json", action="store_true", help="Output raw JSON")

    args = parser.parse_args()

    if args.command == "compare":
        cmd_compare(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()