"""Shields-style SVG badges, Shields.io endpoint JSON, and standalone SVG summary cards."""

from __future__ import annotations

from html import escape
import json
from pathlib import Path
from typing import Optional, Tuple

from .inspector import VerificationSummary

_STATUS_COLORS = {
    "verified": ("#4c1", "brightgreen"),
    "pending": ("#dfb317", "yellow"),
    "draft": ("#9f9f9f", "lightgrey"),
}


def _estimate_text_width(text: str) -> int:
    width = 0.0
    for ch in text:
        if ch in "ilIjtf.,:;!| ":
            width += 4.2
        elif ch in "mwMW%@":
            width += 9.2
        elif ch.isupper():
            width += 7.4
        else:
            width += 6.3
    return int(round(width))


def resolve_badge_spec(
    summary: VerificationSummary,
    *,
    kind: str = "status",
    label: Optional[str] = None,
    palomar_id: Optional[str] = None,
) -> Tuple[str, str, str, str]:
    """Resolve ``(label, message, hex_color, shields_color_name)`` for a badge kind."""
    effective_id = palomar_id or summary.palomar_id

    if kind == "status":
        lbl = label if label is not None else "palomar"
        msg = f"{summary.status} · {effective_id}" if effective_id else summary.status
        hex_c, named_c = _STATUS_COLORS.get(summary.status, ("#9f9f9f", "lightgrey"))
        return lbl, msg, hex_c, named_c

    if kind == "toolchain":
        lbl = label if label is not None else "lean"
        msg = summary.toolchain_short
        hex_c, named_c = ("#007ec6", "blue") if summary.toolchain else ("#9f9f9f", "lightgrey")
        return lbl, msg, hex_c, named_c

    if kind == "axioms":
        lbl = label if label is not None else "axioms"
        if summary.axioms_are_standard:
            return lbl, "standard", "#4c1", "brightgreen"
        return lbl, f"{len(summary.permitted_axioms)} permitted", "#fe7d37", "orange"

    if kind == "theorems":
        lbl = label if label is not None else "theorems"
        if summary.theorems_count == 0:
            return lbl, "0", "#9f9f9f", "lightgrey"
        if summary.total_holes == 0:
            return lbl, f"{summary.theorems_count} verified", "#4c1", "brightgreen"
        return lbl, f"{summary.theorems_count} ({summary.total_holes} sorry)", "#e05d44", "red"

    raise ValueError(f"Unsupported badge kind: {kind}")


def render_badge_svg(
    summary: VerificationSummary,
    *,
    kind: str = "status",
    style: str = "flat",
    label: Optional[str] = None,
    palomar_id: Optional[str] = None,
) -> str:
    """Render a crisp Shields-style SVG badge (``flat`` or ``flat-square``)."""
    if style not in ("flat", "flat-square"):
        raise ValueError(f"Unsupported badge style: {style}")

    lbl, msg, hex_color, _ = resolve_badge_spec(
        summary, kind=kind, label=label, palomar_id=palomar_id
    )

    label_text_w = _estimate_text_width(lbl)
    msg_text_w = _estimate_text_width(msg)
    label_w = label_text_w + 12
    msg_w = msg_text_w + 12
    total_w = label_w + msg_w

    label_x = int(round((label_w / 2.0) * 10))
    msg_x = int(round((label_w + msg_w / 2.0) * 10))
    label_len = label_text_w * 10
    msg_len = msg_text_w * 10

    esc_lbl = escape(lbl)
    esc_msg = escape(msg)
    aria = f"{esc_lbl}: {esc_msg}"

    if style == "flat-square":
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="20" '
            f'role="img" aria-label="{aria}">\n'
            f"  <title>{aria}</title>\n"
            f'  <g shape-rendering="crispEdges">\n'
            f'    <rect width="{label_w}" height="20" fill="#555"/>\n'
            f'    <rect x="{label_w}" width="{msg_w}" height="20" fill="{hex_color}"/>\n'
            f"  </g>\n"
            f'  <g fill="#fff" text-anchor="middle" '
            f'font-family="Verdana,Geneva,DejaVu Sans,sans-serif" '
            f'text-rendering="geometricPrecision" font-size="110">\n'
            f'    <text x="{label_x}" y="140" transform="scale(.1)" '
            f'fill="#fff" textLength="{label_len}">{esc_lbl}</text>\n'
            f'    <text x="{msg_x}" y="140" transform="scale(.1)" '
            f'fill="#fff" textLength="{msg_len}">{esc_msg}</text>\n'
            f"  </g>\n"
            f"</svg>\n"
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="20" '
        f'role="img" aria-label="{aria}">\n'
        f"  <title>{aria}</title>\n"
        f'  <linearGradient id="s" x2="0" y2="100%">\n'
        f'    <stop offset="0" stop-color="#bbb" stop-opacity=".1"/>\n'
        f'    <stop offset="1" stop-opacity=".1"/>\n'
        f"  </linearGradient>\n"
        f'  <clipPath id="r">\n'
        f'    <rect width="{total_w}" height="20" rx="3" fill="#fff"/>\n'
        f"  </clipPath>\n"
        f'  <g clip-path="url(#r)">\n'
        f'    <rect width="{label_w}" height="20" fill="#555"/>\n'
        f'    <rect x="{label_w}" width="{msg_w}" height="20" fill="{hex_color}"/>\n'
        f'    <rect width="{total_w}" height="20" fill="url(#s)"/>\n'
        f"  </g>\n"
        f'  <g fill="#fff" text-anchor="middle" '
        f'font-family="Verdana,Geneva,DejaVu Sans,sans-serif" '
        f'text-rendering="geometricPrecision" font-size="110">\n'
        f'    <text aria-hidden="true" x="{label_x}" y="150" fill="#010101" '
        f'fill-opacity=".3" transform="scale(.1)" textLength="{label_len}">{esc_lbl}</text>\n'
        f'    <text x="{label_x}" y="140" transform="scale(.1)" '
        f'fill="#fff" textLength="{label_len}">{esc_lbl}</text>\n'
        f'    <text aria-hidden="true" x="{msg_x}" y="150" fill="#010101" '
        f'fill-opacity=".3" transform="scale(.1)" textLength="{msg_len}">{esc_msg}</text>\n'
        f'    <text x="{msg_x}" y="140" transform="scale(.1)" '
        f'fill="#fff" textLength="{msg_len}">{esc_msg}</text>\n'
        f"  </g>\n"
        f"</svg>\n"
    )


def render_endpoint_json(
    summary: VerificationSummary,
    *,
    kind: str = "status",
    style: str = "flat",
    label: Optional[str] = None,
    palomar_id: Optional[str] = None,
) -> str:
    """Render a Shields.io dynamic endpoint JSON payload (schemaVersion 1)."""
    lbl, msg, _, named_color = resolve_badge_spec(
        summary, kind=kind, label=label, palomar_id=palomar_id
    )
    payload = {
        "schemaVersion": 1,
        "label": lbl,
        "message": msg,
        "color": named_color,
        "style": style,
    }
    return json.dumps(payload, indent=2) + "\n"


def render_card_svg(
    summary: VerificationSummary,
    *,
    theme: str = "light",
    palomar_id: Optional[str] = None,
) -> str:
    """Render a standalone light or dark SVG verification summary card."""
    if theme not in ("light", "dark"):
        raise ValueError(f"Unsupported card theme: {theme}")

    if theme == "dark":
        bg = "#0d1117"
        border = "#30363d"
        tile_bg = "#161b22"
        title_fg = "#f0f6fc"
        muted_fg = "#8b949e"
        value_fg = "#e6edf3"
    else:
        bg = "#ffffff"
        border = "#d0d7de"
        tile_bg = "#f6f8fa"
        title_fg = "#1f2328"
        muted_fg = "#59636e"
        value_fg = "#1f2328"

    status_hex, _ = _STATUS_COLORS.get(summary.status, ("#9f9f9f", "lightgrey"))
    effective_id = palomar_id or summary.palomar_id

    title_text = summary.project_name
    if len(title_text) > 38:
        title_text = title_text[:35] + "..."
    esc_title = escape(title_text)
    esc_status = escape(summary.status.upper())
    esc_toolchain = escape(summary.toolchain_short)
    esc_theorems = escape(str(summary.theorems_count))
    axioms_label = "standard" if summary.axioms_are_standard else f"{len(summary.permitted_axioms)} permitted"
    esc_axioms = escape(axioms_label)
    esc_sorries = escape(str(summary.total_holes))
    subtitle_parts = []
    if effective_id:
        subtitle_parts.append(f"Palomar ID: {effective_id}")
    if summary.schema_version:
        subtitle_parts.append(f"Schema {summary.schema_version}")
    subtitle = " · ".join(subtitle_parts) if subtitle_parts else "Lean 4 Palomar Verification"
    esc_subtitle = escape(subtitle)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="480" height="196" '
        f'viewBox="0 0 480 196" role="img" aria-label="{esc_title}: {esc_status}">\n'
        f"  <title>{esc_title} — {esc_status}</title>\n"
        f'  <rect x="0.5" y="0.5" width="479" height="195" rx="10" fill="{bg}" stroke="{border}"/>\n'
        f'  <rect x="0.5" y="0.5" width="479" height="6" rx="3" fill="{status_hex}"/>\n'
        f'  <g font-family="Verdana,Geneva,DejaVu Sans,sans-serif">\n'
        f'    <text x="20" y="38" font-size="16" font-weight="700" fill="{title_fg}">{esc_title}</text>\n'
        f'    <text x="20" y="56" font-size="11" fill="{muted_fg}">{esc_subtitle}</text>\n'
        f'    <rect x="374" y="20" width="86" height="24" rx="12" fill="{status_hex}"/>\n'
        f'    <text x="417" y="36" font-size="11" font-weight="700" text-anchor="middle" fill="#ffffff">{esc_status}</text>\n'
        f'    <rect x="20" y="72" width="214" height="48" rx="6" fill="{tile_bg}" stroke="{border}"/>\n'
        f'    <text x="32" y="90" font-size="10" fill="{muted_fg}">LEAN TOOLCHAIN</text>\n'
        f'    <text x="32" y="109" font-size="13" font-weight="700" fill="{value_fg}">{esc_toolchain}</text>\n'
        f'    <rect x="246" y="72" width="214" height="48" rx="6" fill="{tile_bg}" stroke="{border}"/>\n'
        f'    <text x="258" y="90" font-size="10" fill="{muted_fg}">THEOREMS</text>\n'
        f'    <text x="258" y="109" font-size="13" font-weight="700" fill="{value_fg}">{esc_theorems}</text>\n'
        f'    <rect x="20" y="130" width="214" height="48" rx="6" fill="{tile_bg}" stroke="{border}"/>\n'
        f'    <text x="32" y="148" font-size="10" fill="{muted_fg}">AXIOMS</text>\n'
        f'    <text x="32" y="167" font-size="13" font-weight="700" fill="{value_fg}">{esc_axioms}</text>\n'
        f'    <rect x="246" y="130" width="214" height="48" rx="6" fill="{tile_bg}" stroke="{border}"/>\n'
        f'    <text x="258" y="148" font-size="10" fill="{muted_fg}">SORRY / HOLES</text>\n'
        f'    <text x="258" y="167" font-size="13" font-weight="700" fill="{value_fg}">{esc_sorries}</text>\n'
        f"  </g>\n"
        f"</svg>\n"
    )


def write_text_output(output_path: Path, content: str) -> Path:
    """Write text/SVG/JSON output to ``output_path``, creating parent directories if needed."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")
    return output_path
