"""Command-line interface for lean-palomar-badge."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Optional, Sequence

from . import __version__
from .inspector import inspect_repo
from .portfolio import format_portfolio, scan_portfolio
from .reporters import format_inspection
from .svg import (
    render_badge_svg,
    render_card_svg,
    render_endpoint_json,
    write_text_output,
)


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="lean-palomar-badge",
        description="Generate Palomar verification SVG badges, Shields.io endpoints, summary cards, and portfolio tables for Lean 4 repositories.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # inspect
    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Inspect a Palomar-style Lean 4 repository and output a verification summary.",
    )
    inspect_parser.add_argument("repo_dir", help="Path to the Lean 4 repository directory.")
    inspect_parser.add_argument(
        "--format",
        choices=("text", "json", "markdown"),
        default="text",
        help="Output format (default: text).",
    )
    inspect_parser.add_argument(
        "--palomar-id",
        default=None,
        help="Optional Palomar registry ID override.",
    )

    # badge
    badge_parser = subparsers.add_parser(
        "badge",
        help="Generate a Shields-style SVG badge or Shields.io endpoint JSON.",
    )
    badge_parser.add_argument("repo_dir", help="Path to the Lean 4 repository directory.")
    badge_parser.add_argument(
        "-o",
        "--output",
        required=True,
        help="Output path for the generated SVG badge or JSON endpoint.",
    )
    badge_parser.add_argument(
        "--kind",
        choices=("status", "toolchain", "axioms", "theorems"),
        default="status",
        help="Badge metric kind (default: status).",
    )
    badge_parser.add_argument(
        "--style",
        choices=("flat", "flat-square"),
        default="flat",
        help="Badge visual style (default: flat).",
    )
    badge_parser.add_argument(
        "--label",
        default=None,
        help="Optional custom left-hand badge label.",
    )
    badge_parser.add_argument(
        "--palomar-id",
        default=None,
        help="Optional Palomar registry ID.",
    )
    badge_parser.add_argument(
        "--endpoint-json",
        action="store_true",
        help="Emit Shields.io dynamic endpoint JSON instead of an SVG.",
    )

    # card
    card_parser = subparsers.add_parser(
        "card",
        help="Generate a standalone light or dark SVG verification summary card.",
    )
    card_parser.add_argument("repo_dir", help="Path to the Lean 4 repository directory.")
    card_parser.add_argument(
        "-o",
        "--output",
        required=True,
        help="Output path for the generated SVG card.",
    )
    card_parser.add_argument(
        "--theme",
        choices=("light", "dark"),
        default="light",
        help="Card color theme (default: light).",
    )
    card_parser.add_argument(
        "--palomar-id",
        default=None,
        help="Optional Palomar registry ID.",
    )

    # portfolio
    portfolio_parser = subparsers.add_parser(
        "portfolio",
        help="Scan immediate subdirectories and emit a portfolio summary table.",
    )
    portfolio_parser.add_argument("parent_dir", help="Parent directory containing Palomar repos.")
    portfolio_parser.add_argument(
        "--format",
        choices=("markdown", "json", "html"),
        default="markdown",
        help="Output format (default: markdown).",
    )
    portfolio_parser.add_argument(
        "--base-url",
        default=None,
        help="Optional base URL (e.g. GitHub org URL) to link repository names.",
    )

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Entry point for the lean-palomar-badge CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "inspect":
        target = Path(args.repo_dir)
        if not target.is_dir():
            print(f"Error: repository directory not found: {args.repo_dir}", file=sys.stderr)
            return 2
        summary = inspect_repo(target, palomar_id=args.palomar_id)
        sys.stdout.write(format_inspection(summary, fmt=args.format))
        return 0

    if args.command == "badge":
        target = Path(args.repo_dir)
        if not target.is_dir():
            print(f"Error: repository directory not found: {args.repo_dir}", file=sys.stderr)
            return 2
        summary = inspect_repo(target, palomar_id=args.palomar_id)
        if args.endpoint_json:
            content = render_endpoint_json(
                summary,
                kind=args.kind,
                style=args.style,
                label=args.label,
                palomar_id=args.palomar_id,
            )
        else:
            content = render_badge_svg(
                summary,
                kind=args.kind,
                style=args.style,
                label=args.label,
                palomar_id=args.palomar_id,
            )
        out_path = write_text_output(Path(args.output), content)
        print(f"Wrote {args.kind} badge to {out_path}")
        return 0

    if args.command == "card":
        target = Path(args.repo_dir)
        if not target.is_dir():
            print(f"Error: repository directory not found: {args.repo_dir}", file=sys.stderr)
            return 2
        summary = inspect_repo(target, palomar_id=args.palomar_id)
        svg = render_card_svg(summary, theme=args.theme, palomar_id=args.palomar_id)
        out_path = write_text_output(Path(args.output), svg)
        print(f"Wrote {args.theme} card to {out_path}")
        return 0

    if args.command == "portfolio":
        target = Path(args.parent_dir)
        if not target.is_dir():
            print(f"Error: portfolio directory not found: {args.parent_dir}", file=sys.stderr)
            return 2
        summaries = scan_portfolio(target)
        sys.stdout.write(format_portfolio(summaries, fmt=args.format, base_url=args.base_url))
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
