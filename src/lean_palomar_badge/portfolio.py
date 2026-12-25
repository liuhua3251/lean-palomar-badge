"""Portfolio scanner and Markdown/JSON/HTML table renderers for Palomar repositories."""

from __future__ import annotations

from html import escape
import json
from pathlib import Path
from typing import List, Optional, Sequence

from .inspector import VerificationSummary, inspect_repo


def scan_portfolio(parent_dir: Path) -> List[VerificationSummary]:
    """Scan immediate subdirectories containing ``comparator.json`` or ``formalization.yaml``."""
    root = parent_dir.resolve()
    if not root.exists():
        raise FileNotFoundError(f"Portfolio directory does not exist: {parent_dir}")
    if not root.is_dir():
        raise NotADirectoryError(f"Path is not a directory: {parent_dir}")

    summaries: List[VerificationSummary] = []
    for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if (child / "comparator.json").is_file() or (child / "formalization.yaml").is_file():
            summaries.append(inspect_repo(child))

    summaries.sort(key=lambda s: (s.project_name.lower(), s.dir_name.lower()))
    return summaries


def _repo_url(base_url: Optional[str], dir_name: str) -> Optional[str]:
    if not base_url or not base_url.strip():
        return None
    return f"{base_url.rstrip('/')}/{dir_name}"


def format_portfolio_markdown(
    summaries: Sequence[VerificationSummary],
    *,
    base_url: Optional[str] = None,
) -> str:
    """Render portfolio summaries as a Markdown table."""
    if not summaries:
        return "_No Palomar repositories found._\n"

    lines = [
        "| Project | Status | Toolchain | Theorems | Axioms | Sorries |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for s in summaries:
        url = _repo_url(base_url, s.dir_name)
        name_cell = f"[{s.project_name}]({url})" if url else s.project_name
        axioms_cell = "standard" if s.axioms_are_standard else f"{len(s.permitted_axioms)} permitted"
        lines.append(
            f"| {name_cell} | `{s.status}` | `{s.toolchain_short}` | "
            f"{s.theorems_count} | {axioms_cell} | {s.total_holes} |"
        )
    return "\n".join(lines) + "\n"


def format_portfolio_json(
    summaries: Sequence[VerificationSummary],
    *,
    base_url: Optional[str] = None,
) -> str:
    """Render portfolio summaries as JSON."""
    entries = []
    for s in summaries:
        item = s.to_dict()
        url = _repo_url(base_url, s.dir_name)
        if url:
            item["url"] = url
        entries.append(item)
    return json.dumps(entries, indent=2) + "\n"


def format_portfolio_html(
    summaries: Sequence[VerificationSummary],
    *,
    base_url: Optional[str] = None,
) -> str:
    """Render portfolio summaries as a self-contained HTML table."""
    rows: List[str] = []
    for s in summaries:
        url = _repo_url(base_url, s.dir_name)
        esc_name = escape(s.project_name)
        if url:
            name_html = f'<a href="{escape(url)}">{esc_name}</a>'
        else:
            name_html = esc_name
        axioms_str = "standard" if s.axioms_are_standard else f"{len(s.permitted_axioms)} permitted"
        rows.append(
            "    <tr>"
            f"<td>{name_html}</td>"
            f"<td><code>{escape(s.status)}</code></td>"
            f"<td><code>{escape(s.toolchain_short)}</code></td>"
            f"<td>{s.theorems_count}</td>"
            f"<td>{escape(axioms_str)}</td>"
            f"<td>{s.total_holes}</td>"
            "</tr>"
        )

    body = "\n".join(rows) if rows else '    <tr><td colspan="6">No Palomar repositories found.</td></tr>'
    return (
        "<table>\n"
        "  <thead>\n"
        "    <tr><th>Project</th><th>Status</th><th>Toolchain</th>"
        "<th>Theorems</th><th>Axioms</th><th>Sorries</th></tr>\n"
        "  </thead>\n"
        "  <tbody>\n"
        f"{body}\n"
        "  </tbody>\n"
        "</table>\n"
    )


def format_portfolio(
    summaries: Sequence[VerificationSummary],
    fmt: str = "markdown",
    *,
    base_url: Optional[str] = None,
) -> str:
    """Dispatch portfolio rendering to markdown, json, or html."""
    if fmt == "markdown":
        return format_portfolio_markdown(summaries, base_url=base_url)
    if fmt == "json":
        return format_portfolio_json(summaries, base_url=base_url)
    if fmt == "html":
        return format_portfolio_html(summaries, base_url=base_url)
    raise ValueError(f"Unsupported portfolio format: {fmt}")
