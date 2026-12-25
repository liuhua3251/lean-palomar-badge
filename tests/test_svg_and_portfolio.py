"""Unit tests for SVG badges, Shields.io endpoint JSON, cards, and portfolio tables."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from lean_palomar_badge.inspector import VerificationSummary
from lean_palomar_badge.portfolio import format_portfolio, scan_portfolio
from lean_palomar_badge.svg import (
    render_badge_svg,
    render_card_svg,
    render_endpoint_json,
)


def _sample_summary(**overrides) -> VerificationSummary:
    base = dict(
        repo_dir="/tmp/repo",
        dir_name="prime-thm",
        project_name="Prime Theorem",
        palomar_id="PLM-0007",
        schema_version="0.4",
        toolchain="leanprover/lean4:v4.35.0-rc2",
        theorems_count=3,
        permitted_axioms=["propext", "Classical.choice", "Quot.sound"],
        sorry_count=0,
        admit_count=0,
        native_decide_count=0,
        status="verified",
        has_formalization_yaml=True,
        has_comparator_json=True,
        has_lean_toolchain=True,
    )
    base.update(overrides)
    return VerificationSummary(**base)


class TestSvgAndPortfolio(unittest.TestCase):
    def test_badge_svg_all_kinds_valid_xml(self) -> None:
        summary = _sample_summary()
        for kind in ("status", "toolchain", "axioms", "theorems"):
            svg = render_badge_svg(summary, kind=kind, style="flat")
            root = ET.fromstring(svg)
            self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("verified · PLM-0007", render_badge_svg(summary, kind="status"))
        self.assertIn("v4.35.0-rc2", render_badge_svg(summary, kind="toolchain"))
        self.assertIn("standard", render_badge_svg(summary, kind="axioms"))
        self.assertIn("3 verified", render_badge_svg(summary, kind="theorems"))

    def test_badge_flat_square_custom_label_and_xml_escaping(self) -> None:
        summary = _sample_summary(status="pending", palomar_id=None)
        svg = render_badge_svg(summary, kind="status", style="flat-square", label="A & B")
        ET.fromstring(svg)
        self.assertIn('shape-rendering="crispEdges"', svg)
        self.assertIn("A &amp; B", svg)
        self.assertIn("#dfb317", svg)

    def test_badge_non_standard_axioms_and_sorry_theorems(self) -> None:
        summary = _sample_summary(
            permitted_axioms=["propext", "ExtraAxiom"],
            sorry_count=2,
            status="draft",
        )
        ax_svg = render_badge_svg(summary, kind="axioms")
        self.assertIn("2 permitted", ax_svg)
        self.assertIn("#fe7d37", ax_svg)

        thm_svg = render_badge_svg(summary, kind="theorems")
        self.assertIn("3 (2 sorry)", thm_svg)
        self.assertIn("#e05d44", thm_svg)

    def test_endpoint_json_schema_v1(self) -> None:
        summary = _sample_summary()
        raw = render_endpoint_json(summary, kind="status", style="flat-square")
        data = json.loads(raw)
        self.assertEqual(data["schemaVersion"], 1)
        self.assertEqual(data["label"], "palomar")
        self.assertEqual(data["message"], "verified · PLM-0007")
        self.assertEqual(data["color"], "brightgreen")
        self.assertEqual(data["style"], "flat-square")

    def test_card_svg_light_and_dark_themes(self) -> None:
        summary = _sample_summary(project_name="A Very Long Formalization Project Title Exceeding Limit")
        for theme, expected_bg in (("light", "#ffffff"), ("dark", "#0d1117")):
            svg = render_card_svg(summary, theme=theme)
            root = ET.fromstring(svg)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertIn(expected_bg, svg)
            self.assertIn("VERIFIED", svg)
            self.assertIn("PLM-0007", svg)
            self.assertIn("v4.35.0-rc2", svg)

    def test_portfolio_scan_and_sorting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            # Repo B
            b = parent / "beta-repo"
            b.mkdir()
            (b / "formalization.yaml").write_text('title: "Beta Project"\n', encoding="utf-8")
            (b / "comparator.json").write_text('{"theorems": ["b1"]}\n', encoding="utf-8")
            (b / "lean-toolchain").write_text("leanprover/lean4:v4.35.0-rc2\n", encoding="utf-8")

            # Repo A (comparator only -> pending)
            a = parent / "alpha-repo"
            a.mkdir()
            (a / "comparator.json").write_text('{"theorems": ["a1", "a2"]}\n', encoding="utf-8")
            (a / "lean-toolchain").write_text("leanprover/lean4:v4.35.0\n", encoding="utf-8")

            # Non-Palomar dir and hidden dir should be ignored
            (parent / "notes").mkdir()
            (parent / ".hidden").mkdir()
            (parent / ".hidden" / "comparator.json").write_text("{}", encoding="utf-8")

            summaries = scan_portfolio(parent)
            self.assertEqual([s.dir_name for s in summaries], ["alpha-repo", "beta-repo"])
            self.assertEqual(summaries[0].status, "pending")
            self.assertEqual(summaries[1].status, "verified")

    def test_portfolio_markdown_json_html_with_base_url(self) -> None:
        s1 = _sample_summary(dir_name="alpha", project_name="Alpha")
        s2 = _sample_summary(dir_name="beta", project_name="Beta", status="draft", sorry_count=1)
        base = "/repos/org/"

        md = format_portfolio([s1, s2], "markdown", base_url=base)
        self.assertIn("[Alpha](/repos/org/alpha)", md)
        self.assertIn("`draft`", md)

        js = json.loads(format_portfolio([s1, s2], "json", base_url=base))
        self.assertEqual(len(js), 2)
        self.assertEqual(js[0]["url"], "/repos/org/alpha")

        html = format_portfolio([s1, s2], "html", base_url=base)
        self.assertIn('<a href="/repos/org/beta">Beta</a>', html)
        self.assertIn("<table>", html)

    def test_portfolio_empty_formatting(self) -> None:
        self.assertIn("No Palomar repositories found", format_portfolio([], "markdown"))
        self.assertEqual(json.loads(format_portfolio([], "json")), [])
        self.assertIn("No Palomar repositories found", format_portfolio([], "html"))


if __name__ == "__main__":
    unittest.main()
