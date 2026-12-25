"""End-to-end CLI tests for lean-palomar-badge."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from lean_palomar_badge.cli import main


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(argv)
    return rc, out.getvalue(), err.getvalue()


class TestCLI(unittest.TestCase):
    def _create_repo(self, root: Path) -> None:
        root.mkdir(parents=True, exist_ok=True)
        (root / "formalization.yaml").write_text(
            'schema_version: "0.4"\n'
            'title: "CLI Demo"\n'
            'palomar_id: "PLM-100"\n',
            encoding="utf-8",
        )
        (root / "comparator.json").write_text(
            json.dumps(
                {
                    "theorems": ["Demo.t1"],
                    "permitted_axioms": ["propext", "Classical.choice", "Quot.sound"],
                }
            ),
            encoding="utf-8",
        )
        (root / "lean-toolchain").write_text("leanprover/lean4:v4.35.0-rc2\n", encoding="utf-8")
        (root / "Solution.lean").write_text("theorem t1 : True := trivial\n", encoding="utf-8")

    def test_inspect_text_json_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "demo"
            self._create_repo(repo)

            rc_t, out_t, _ = _run_cli(["inspect", str(repo), "--format", "text"])
            self.assertEqual(rc_t, 0)
            self.assertIn("CLI Demo", out_t)
            self.assertIn("verified", out_t)

            rc_j, out_j, _ = _run_cli(["inspect", str(repo), "--format", "json"])
            self.assertEqual(rc_j, 0)
            self.assertEqual(json.loads(out_j)["status"], "verified")

            rc_m, out_m, _ = _run_cli(["inspect", str(repo), "--format", "markdown"])
            self.assertEqual(rc_m, 0)
            self.assertIn("# CLI Demo", out_m)

    def test_badge_svg_and_endpoint_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "demo"
            self._create_repo(repo)
            svg_out = Path(tmp) / "out" / "badge.svg"
            json_out = Path(tmp) / "out" / "endpoint.json"

            rc_s, _, _ = _run_cli(
                ["badge", str(repo), "-o", str(svg_out), "--kind", "theorems", "--style", "flat-square"]
            )
            self.assertEqual(rc_s, 0)
            ET.fromstring(svg_out.read_text(encoding="utf-8"))

            rc_e, _, _ = _run_cli(
                ["badge", str(repo), "-o", str(json_out), "--endpoint-json", "--palomar-id", "PLM-999"]
            )
            self.assertEqual(rc_e, 0)
            data = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(data["schemaVersion"], 1)
            self.assertIn("PLM-999", data["message"])

    def test_card_light_and_dark(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "demo"
            self._create_repo(repo)
            card_out = Path(tmp) / "card.svg"
            rc, _, _ = _run_cli(["card", str(repo), "-o", str(card_out), "--theme", "dark"])
            self.assertEqual(rc, 0)
            text = card_out.read_text(encoding="utf-8")
            ET.fromstring(text)
            self.assertIn("#0d1117", text)

    def test_portfolio_cli_all_formats(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            self._create_repo(parent / "repo-one")

            rc_m, out_m, _ = _run_cli(
                ["portfolio", str(parent), "--format", "markdown", "--base-url", "https://github.com/org"]
            )
            self.assertEqual(rc_m, 0)
            self.assertIn("[CLI Demo](https://github.com/org/repo-one)", out_m)

            rc_j, out_j, _ = _run_cli(["portfolio", str(parent), "--format", "json"])
            self.assertEqual(rc_j, 0)
            self.assertEqual(len(json.loads(out_j)), 1)

            rc_h, out_h, _ = _run_cli(["portfolio", str(parent), "--format", "html"])
            self.assertEqual(rc_h, 0)
            self.assertIn("<table>", out_h)

    def test_missing_directory_returns_exit_code_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "missing")
            for argv in (
                ["inspect", missing],
                ["badge", missing, "-o", str(Path(tmp) / "b.svg")],
                ["card", missing, "-o", str(Path(tmp) / "c.svg")],
                ["portfolio", missing],
            ):
                rc, _, err = _run_cli(argv)
                self.assertEqual(rc, 2)
                self.assertIn("not found", err)

    def test_version_flag(self) -> None:
        out = io.StringIO()
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stdout(out):
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("0.1.0", out.getvalue())


if __name__ == "__main__":
    unittest.main()
