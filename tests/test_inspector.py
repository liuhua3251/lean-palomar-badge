"""Unit tests for the Palomar repository inspector."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from lean_palomar_badge.inspector import inspect_repo


def _write(root: Path, rel: str, content: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _make_verified_repo(root: Path) -> None:
    _write(
        root,
        "formalization.yaml",
        'schema_version: "0.4"\n'
        'palomar_id: "PLM-0001"\n'
        'title: "Sample Theorem"\n',
    )
    _write(
        root,
        "comparator.json",
        json.dumps(
            {
                "theorems": ["Sample.thm1", "Sample.thm2"],
                "permitted_axioms": ["propext", "Classical.choice", "Quot.sound"],
            }
        ),
    )
    _write(root, "lean-toolchain", "leanprover/lean4:v4.35.0-rc2\n")
    _write(root, "Challenge.lean", "theorem thm1 : True := by sorry\n")
    _write(root, "Solution.lean", "theorem thm1 : True := trivial\n")


class TestInspector(unittest.TestCase):
    def test_verified_repo_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "sample-repo"
            root.mkdir()
            _make_verified_repo(root)
            s = inspect_repo(root)
            self.assertEqual(s.project_name, "Sample Theorem")
            self.assertEqual(s.palomar_id, "PLM-0001")
            self.assertEqual(s.schema_version, "0.4")
            self.assertEqual(s.toolchain_short, "v4.35.0-rc2")
            self.assertEqual(s.theorems_count, 2)
            self.assertTrue(s.axioms_are_standard)
            self.assertEqual(s.total_holes, 0)
            self.assertEqual(s.status, "verified")

    def test_ignores_sorry_inside_challenge_file_and_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_verified_repo(root)
            _write(root, "Challenge/Sub.lean", "theorem c : True := by sorry\n")
            s = inspect_repo(root)
            self.assertEqual(s.sorry_count, 0)
            self.assertEqual(s.status, "verified")

    def test_detects_sorry_admit_and_native_decide_in_solution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_verified_repo(root)
            _write(
                root,
                "Solution.lean",
                "theorem t1 : True := by sorry\n"
                "theorem t2 : True := by admit\n"
                "theorem t3 : 1 = 1 := by native_decide\n",
            )
            s = inspect_repo(root)
            self.assertEqual(s.sorry_count, 1)
            self.assertEqual(s.admit_count, 1)
            self.assertEqual(s.native_decide_count, 1)
            self.assertEqual(s.total_holes, 3)
            self.assertEqual(s.status, "draft")

    def test_ignores_sorry_inside_comments_and_strings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_verified_repo(root)
            _write(
                root,
                "Solution.lean",
                "-- sorry admit native_decide\n"
                "/- nested /- sorry -/ admit -/\n"
                'def msg : String := "sorry admit native_decide"\n'
                "theorem ok : True := trivial\n",
            )
            s = inspect_repo(root)
            self.assertEqual(s.total_holes, 0)
            self.assertEqual(s.status, "verified")

    def test_skips_lake_and_git_directories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_verified_repo(root)
            _write(root, ".lake/packages/dep/Foo.lean", "theorem x : True := by sorry\n")
            _write(root, ".git/Hook.lean", "theorem y : True := by admit\n")
            s = inspect_repo(root)
            self.assertEqual(s.total_holes, 0)
            self.assertEqual(s.status, "verified")

    def test_pending_status_without_formalization_yaml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "pending-repo"
            root.mkdir()
            _make_verified_repo(root)
            (root / "formalization.yaml").unlink()
            s = inspect_repo(root)
            self.assertEqual(s.project_name, "pending-repo")
            self.assertEqual(s.status, "pending")

    def test_draft_status_when_missing_comparator_or_toolchain(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_verified_repo(root)
            (root / "comparator.json").unlink()
            s = inspect_repo(root)
            self.assertEqual(s.status, "draft")
            # Fallback counts theorems from Challenge.lean
            self.assertEqual(s.theorems_count, 1)

    def test_non_standard_axioms_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_verified_repo(root)
            _write(
                root,
                "comparator.json",
                json.dumps(
                    {
                        "theorem": "Sample.main",
                        "permitted_axioms": ["propext", "CustomOracle"],
                    }
                ),
            )
            s = inspect_repo(root)
            self.assertEqual(s.theorems_count, 1)
            self.assertFalse(s.axioms_are_standard)
            self.assertEqual(s.permitted_axioms, ["propext", "CustomOracle"])

    def test_palomar_id_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_verified_repo(root)
            s = inspect_repo(root, palomar_id="PLM-OVERRIDE")
            self.assertEqual(s.palomar_id, "PLM-OVERRIDE")

    def test_missing_repo_raises_file_not_found(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                inspect_repo(Path(tmp) / "does-not-exist")


if __name__ == "__main__":
    unittest.main()
