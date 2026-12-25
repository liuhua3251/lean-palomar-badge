"""Inspection output formatters (text, JSON, Markdown) for lean-palomar-badge."""

from __future__ import annotations

import json

from .inspector import VerificationSummary


def format_inspection_text(summary: VerificationSummary) -> str:
    """Format a VerificationSummary as plain text."""
    axioms_str = (
        "standard"
        if summary.axioms_are_standard
        else ", ".join(summary.permitted_axioms)
    )
    lines = [
        f"Project        : {summary.project_name}",
        f"Status         : {summary.status}",
        f"Palomar ID     : {summary.palomar_id or '-'}",
        f"Schema Version : {summary.schema_version or '-'}",
        f"Toolchain      : {summary.toolchain or 'unknown'}",
        f"Theorems       : {summary.theorems_count}",
        f"Axioms         : {axioms_str}",
        (
            f"Holes          : {summary.total_holes} "
            f"(sorry={summary.sorry_count}, admit={summary.admit_count}, "
            f"native_decide={summary.native_decide_count})"
        ),
    ]
    return "\n".join(lines) + "\n"


def format_inspection_json(summary: VerificationSummary) -> str:
    """Format a VerificationSummary as JSON."""
    return json.dumps(summary.to_dict(), indent=2) + "\n"


def format_inspection_markdown(summary: VerificationSummary) -> str:
    """Format a VerificationSummary as Markdown."""
    axioms_str = (
        "standard"
        if summary.axioms_are_standard
        else ", ".join(f"`{a}`" for a in summary.permitted_axioms)
    )
    lines = [
        f"# {summary.project_name}",
        "",
        "| Field | Value |",
        "| --- | --- |",
        f"| Status | `{summary.status}` |",
        f"| Palomar ID | `{summary.palomar_id or '-'}` |",
        f"| Schema Version | `{summary.schema_version or '-'}` |",
        f"| Lean Toolchain | `{summary.toolchain or 'unknown'}` |",
        f"| Theorems | {summary.theorems_count} |",
        f"| Permitted Axioms | {axioms_str} |",
        f"| Sorry / Holes | {summary.total_holes} |",
    ]
    return "\n".join(lines) + "\n"


def format_inspection(summary: VerificationSummary, fmt: str = "text") -> str:
    """Dispatch inspection formatting to text, json, or markdown."""
    if fmt == "text":
        return format_inspection_text(summary)
    if fmt == "json":
        return format_inspection_json(summary)
    if fmt == "markdown":
        return format_inspection_markdown(summary)
    raise ValueError(f"Unsupported format: {fmt}")
