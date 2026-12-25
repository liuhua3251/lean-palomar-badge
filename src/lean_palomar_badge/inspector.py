"""Inspect local Palomar-style Lean 4 repositories for verification metadata."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

from .yaml_subset import YAMLParseError, loads as loads_yaml

STANDARD_LEAN_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

_SORRY_RE = re.compile(r"\bsorry\b")
_ADMIT_RE = re.compile(r"\badmit\b")
_NATIVE_DECIDE_RE = re.compile(r"\bnative_decide\b")
_THEOREM_DECL_RE = re.compile(r"^\s*(?:@\[[^\]]*\]\s*)*(?:noncomputable\s+)?theorem\s+", re.MULTILINE)


@dataclass
class VerificationSummary:
    """Structured verification metadata extracted from a Palomar-style Lean 4 repository."""

    repo_dir: str
    dir_name: str
    project_name: str
    palomar_id: Optional[str]
    schema_version: Optional[str]
    toolchain: Optional[str]
    theorems_count: int
    permitted_axioms: List[str] = field(default_factory=list)
    sorry_count: int = 0
    admit_count: int = 0
    native_decide_count: int = 0
    status: str = "draft"  # "verified", "pending", "draft"
    has_formalization_yaml: bool = False
    has_comparator_json: bool = False
    has_lean_toolchain: bool = False

    @property
    def toolchain_short(self) -> str:
        """Return the short version tag from ``lean-toolchain`` (e.g. ``v4.35.0-rc2``)."""
        if not self.toolchain:
            return "unknown"
        if ":" in self.toolchain:
            return self.toolchain.split(":", 1)[1].strip()
        return self.toolchain.strip()

    @property
    def total_holes(self) -> int:
        """Total count of sorry, admit, and native_decide occurrences in solution code."""
        return self.sorry_count + self.admit_count + self.native_decide_count

    @property
    def axioms_are_standard(self) -> bool:
        """Return True if no non-standard axioms are permitted."""
        return all(ax in STANDARD_LEAN_AXIOMS for ax in self.permitted_axioms)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to a JSON-serializable dictionary."""
        return {
            "repo_dir": self.repo_dir,
            "dir_name": self.dir_name,
            "project_name": self.project_name,
            "palomar_id": self.palomar_id,
            "schema_version": self.schema_version,
            "toolchain": self.toolchain,
            "toolchain_short": self.toolchain_short,
            "theorems_count": self.theorems_count,
            "permitted_axioms": list(self.permitted_axioms),
            "axioms_are_standard": self.axioms_are_standard,
            "sorry_count": self.sorry_count,
            "admit_count": self.admit_count,
            "native_decide_count": self.native_decide_count,
            "total_holes": self.total_holes,
            "status": self.status,
            "has_formalization_yaml": self.has_formalization_yaml,
            "has_comparator_json": self.has_comparator_json,
            "has_lean_toolchain": self.has_lean_toolchain,
        }


def _strip_comments_and_strings(source: str) -> str:
    """Strip Lean 4 comments (including nested block comments) and string literals."""
    out: List[str] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        # Block comments /- ... -/ (nested)
        if ch == "/" and i + 1 < n and source[i + 1] == "-":
            depth = 1
            out.append("  ")
            i += 2
            while i < n and depth > 0:
                if source[i] == "/" and i + 1 < n and source[i + 1] == "-":
                    depth += 1
                    out.append("  ")
                    i += 2
                elif source[i] == "-" and i + 1 < n and source[i + 1] == "/":
                    depth -= 1
                    out.append("  ")
                    i += 2
                elif source[i] == "\n":
                    out.append("\n")
                    i += 1
                else:
                    out.append(" ")
                    i += 1
            continue
        # Line comments -- ...
        if ch == "-" and i + 1 < n and source[i + 1] == "-":
            while i < n and source[i] != "\n":
                out.append(" ")
                i += 1
            continue
        # String literals "..."
        if ch == '"':
            out.append(" ")
            i += 1
            while i < n:
                if source[i] == "\\":
                    if i + 1 < n and source[i + 1] == "\n":
                        out.append("\n")
                    else:
                        out.append("  ")
                    i += 2
                elif source[i] == '"':
                    out.append(" ")
                    i += 1
                    break
                else:
                    out.append("\n" if source[i] == "\n" else " ")
                    i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _is_challenge_path(rel_parts: Tuple[str, ...]) -> bool:
    """Return True if a relative path belongs to Challenge.lean or Challenge/."""
    if not rel_parts:
        return False
    first = rel_parts[0]
    return first == "Challenge" or first == "Challenge.lean"


def _scan_non_challenge_holes(root: Path) -> Tuple[int, int, int]:
    """Count ``sorry``, ``admit``, and ``native_decide`` in non-Challenge Lean files."""
    sorry_count = 0
    admit_count = 0
    native_decide_count = 0

    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        rel_dir = current.relative_to(root)
        # Skip .lake, .git, and Challenge directory
        kept: List[str] = []
        for d in sorted(dirnames):
            if d in (".lake", ".git", "__pycache__"):
                continue
            parts = rel_dir.parts + (d,) if str(rel_dir) != "." else (d,)
            if _is_challenge_path(parts):
                continue
            kept.append(d)
        dirnames[:] = kept

        for fname in sorted(filenames):
            if not fname.endswith(".lean"):
                continue
            if fname == "lakefile.lean":
                continue
            parts = rel_dir.parts + (fname,) if str(rel_dir) != "." else (fname,)
            if _is_challenge_path(parts):
                continue
            raw = (current / fname).read_text(encoding="utf-8", errors="replace")
            cleaned = _strip_comments_and_strings(raw)
            sorry_count += len(_SORRY_RE.findall(cleaned))
            admit_count += len(_ADMIT_RE.findall(cleaned))
            native_decide_count += len(_NATIVE_DECIDE_RE.findall(cleaned))

    return sorry_count, admit_count, native_decide_count


def _extract_comparator_info(comp_data: Any) -> Tuple[int, List[str]]:
    """Extract (theorems_count, permitted_axioms) from parsed comparator.json."""
    if not isinstance(comp_data, dict):
        return 0, []

    theorems_count = 0
    for key in ("theorems", "targets", "declarations"):
        val = comp_data.get(key)
        if isinstance(val, list):
            theorems_count = len(val)
            break
    if theorems_count == 0:
        for key in ("theorem", "target", "declaration"):
            val = comp_data.get(key)
            if isinstance(val, str) and val.strip():
                theorems_count = 1
                break

    axioms: List[str] = []
    for key in ("permitted_axioms", "allowed_axioms", "axioms"):
        val = comp_data.get(key)
        if isinstance(val, list):
            axioms = [str(a).strip() for a in val if str(a).strip()]
            break

    return theorems_count, axioms


def _count_challenge_theorems(root: Path) -> int:
    """Fallback theorem count by scanning Challenge.lean or Challenge/*.lean."""
    count = 0
    challenge_file = root / "Challenge.lean"
    if challenge_file.is_file():
        cleaned = _strip_comments_and_strings(
            challenge_file.read_text(encoding="utf-8", errors="replace")
        )
        count += len(_THEOREM_DECL_RE.findall(cleaned))
    challenge_dir = root / "Challenge"
    if challenge_dir.is_dir():
        for p in sorted(challenge_dir.rglob("*.lean")):
            cleaned = _strip_comments_and_strings(
                p.read_text(encoding="utf-8", errors="replace")
            )
            count += len(_THEOREM_DECL_RE.findall(cleaned))
    return count


def inspect_repo(
    repo_dir: Path,
    *,
    palomar_id: Optional[str] = None,
) -> VerificationSummary:
    """Inspect a Palomar-style Lean 4 repository directory and compute its summary."""
    root = repo_dir.resolve()
    if not root.exists():
        raise FileNotFoundError(f"Repository directory does not exist: {repo_dir}")
    if not root.is_dir():
        raise NotADirectoryError(f"Path is not a directory: {repo_dir}")

    dir_name = root.name
    project_name = dir_name
    detected_palomar_id: Optional[str] = None
    schema_version: Optional[str] = None
    explicit_status: Optional[str] = None

    # 1. formalization.yaml
    yaml_path = root / "formalization.yaml"
    has_yaml = False
    if yaml_path.is_file():
        try:
            yaml_data = loads_yaml(yaml_path.read_text(encoding="utf-8", errors="replace"))
            if isinstance(yaml_data, dict):
                has_yaml = True
                for k in ("title", "name", "project"):
                    val = yaml_data.get(k)
                    if isinstance(val, str) and val.strip():
                        project_name = val.strip()
                        break
                for k in ("palomar_id", "id"):
                    val = yaml_data.get(k)
                    if isinstance(val, str) and val.strip():
                        detected_palomar_id = val.strip()
                        break
                for k in ("schema_version", "palomar_version", "version"):
                    val = yaml_data.get(k)
                    if val is not None and str(val).strip():
                        schema_version = str(val).strip()
                        break
                st = yaml_data.get("status")
                if isinstance(st, str) and st.strip().lower() in ("verified", "pending", "draft"):
                    explicit_status = st.strip().lower()
        except YAMLParseError:
            has_yaml = False

    # 2. comparator.json
    comp_path = root / "comparator.json"
    has_comp = False
    theorems_count = 0
    permitted_axioms: List[str] = []
    if comp_path.is_file():
        try:
            comp_data = json.loads(comp_path.read_text(encoding="utf-8", errors="replace"))
            if isinstance(comp_data, dict):
                has_comp = True
                theorems_count, permitted_axioms = _extract_comparator_info(comp_data)
        except json.JSONDecodeError:
            has_comp = False

    if theorems_count == 0:
        theorems_count = _count_challenge_theorems(root)

    # 3. lean-toolchain
    tc_path = root / "lean-toolchain"
    toolchain: Optional[str] = None
    has_tc = False
    if tc_path.is_file():
        lines = [ln.strip() for ln in tc_path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
        if lines:
            toolchain = lines[0]
            has_tc = True

    # 4. Scan non-Challenge Lean files for sorry / admit / native_decide
    sorry_count, admit_count, native_decide_count = _scan_non_challenge_holes(root)
    total_holes = sorry_count + admit_count + native_decide_count

    # 5. Compute verification status
    if total_holes > 0 or not has_comp or not has_tc or theorems_count == 0:
        status = "draft"
    elif explicit_status in ("draft", "pending"):
        status = explicit_status
    elif has_yaml:
        status = "verified"
    else:
        status = "pending"

    final_palomar_id = palomar_id.strip() if palomar_id and palomar_id.strip() else detected_palomar_id

    return VerificationSummary(
        repo_dir=str(repo_dir),
        dir_name=dir_name,
        project_name=project_name,
        palomar_id=final_palomar_id,
        schema_version=schema_version,
        toolchain=toolchain,
        theorems_count=theorems_count,
        permitted_axioms=permitted_axioms,
        sorry_count=sorry_count,
        admit_count=admit_count,
        native_decide_count=native_decide_count,
        status=status,
        has_formalization_yaml=has_yaml,
        has_comparator_json=has_comp,
        has_lean_toolchain=has_tc,
    )
