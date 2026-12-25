"""Zero-dependency parser for the YAML subset used by Palomar formalization.yaml (v0.4)."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple


class YAMLParseError(ValueError):
    """Raised when a YAML subset document cannot be parsed."""


_INT_RE = re.compile(r"^[+-]?(?:0|[1-9][0-9]*)$")
_FLOAT_RE = re.compile(r"^[+-]?(?:[0-9]+\.[0-9]+)$")


def _strip_comment(line: str) -> str:
    """Strip a YAML `# ...` comment outside quotes."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if in_double:
            if ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
        elif in_single:
            if ch == "'":
                in_single = False
        else:
            if ch == '"':
                in_double = True
            elif ch == "'":
                in_single = True
            elif ch == "#" and (idx == 0 or line[idx - 1] in (" ", "\t")):
                return line[:idx]
    return line


def _unescape_double_quoted(raw: str) -> str:
    escapes = {
        '"': '"',
        "\\": "\\",
        "n": "\n",
        "r": "\r",
        "t": "\t",
    }
    out: List[str] = []
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == "\\" and i + 1 < n:
            nxt = raw[i + 1]
            if nxt in escapes:
                out.append(escapes[nxt])
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _split_flow_items(inner: str) -> List[str]:
    """Split comma-separated items inside a YAML flow sequence `[...]`."""
    items: List[str] = []
    buf: List[str] = []
    depth = 0
    in_single = False
    in_double = False
    escaped = False
    for ch in inner:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if in_double:
            buf.append(ch)
            if ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
            continue
        if in_single:
            buf.append(ch)
            if ch == "'":
                in_single = False
            continue
        if ch == '"':
            in_double = True
            buf.append(ch)
        elif ch == "'":
            in_single = True
            buf.append(ch)
        elif ch in "[{":
            depth += 1
            buf.append(ch)
        elif ch in "]}":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            item = "".join(buf).strip()
            if item:
                items.append(item)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        items.append(tail)
    return items


def _parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if not val:
        return ""
    if val.startswith('"') and val.endswith('"') and len(val) >= 2:
        return _unescape_double_quoted(val[1:-1])
    if val.startswith("'") and val.endswith("'") and len(val) >= 2:
        return val[1:-1].replace("''", "'")
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(item) for item in _split_flow_items(inner)]
    lower = val.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    if lower in ("null", "~"):
        return None
    if _INT_RE.match(val):
        return int(val)
    if _FLOAT_RE.match(val):
        return float(val)
    return val


def _find_key_value_sep(line: str) -> int:
    """Return index of the mapping `:` separator outside quotes, or -1."""
    in_single = False
    in_double = False
    escaped = False
    n = len(line)
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if in_double:
            if ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
        elif in_single:
            if ch == "'":
                in_single = False
        else:
            if ch == '"':
                in_double = True
            elif ch == "'":
                in_single = True
            elif ch == ":" and (idx + 1 == n or line[idx + 1] in (" ", "\t")):
                return idx
    return -1


def _parse_block_scalar(
    lines: List[str],
    start_idx: int,
    parent_indent: int,
    indicator: str,
) -> Tuple[str, int]:
    """Parse a folded (`>`, `>-`) or literal (`|`, `|-`) block scalar."""
    folded = indicator.startswith(">")
    strip_trailing = indicator.endswith("-")
    block_lines: List[Tuple[int, str]] = []
    idx = start_idx
    block_indent: Optional[int] = None

    while idx < len(lines):
        raw = lines[idx]
        if not raw.strip():
            block_lines.append((-1, ""))
            idx += 1
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if indent <= parent_indent:
            break
        if block_indent is None:
            block_indent = indent
        trimmed = raw[block_indent:] if len(raw) >= block_indent else raw.lstrip(" ")
        block_lines.append((indent, trimmed))
        idx += 1

    # Drop trailing empty lines for strip chomping
    while block_lines and block_lines[-1][0] == -1:
        block_lines.pop()

    if not block_lines:
        return "", idx

    if folded:
        parts: List[str] = []
        for pos, (ind, text) in enumerate(block_lines):
            if ind == -1:
                parts.append("\n")
            else:
                if pos > 0 and block_lines[pos - 1][0] != -1:
                    parts.append(" ")
                parts.append(text.strip())
        result = "".join(parts)
    else:
        result = "\n".join(text for _, text in block_lines)

    if not strip_trailing:
        result += "\n"
    return result, idx


def _next_significant(lines: List[str], idx: int) -> int:
    while idx < len(lines):
        stripped = _strip_comment(lines[idx]).strip()
        if stripped and stripped not in ("---", "..."):
            return idx
        idx += 1
    return idx


def _parse_node(lines: List[str], idx: int, min_indent: int) -> Tuple[Any, int]:
    idx = _next_significant(lines, idx)
    if idx >= len(lines):
        return {}, idx
    raw = lines[idx]
    indent = len(raw) - len(raw.lstrip(" "))
    if indent < min_indent:
        return {}, idx
    content = _strip_comment(raw).strip()
    if content == "-" or content.startswith("- "):
        return _parse_sequence(lines, idx, indent)
    return _parse_mapping(lines, idx, indent)


def _parse_sequence(lines: List[str], idx: int, seq_indent: int) -> Tuple[List[Any], int]:
    items: List[Any] = []
    n = len(lines)
    while idx < n:
        idx = _next_significant(lines, idx)
        if idx >= n:
            break
        raw = lines[idx]
        indent = len(raw) - len(raw.lstrip(" "))
        if indent < seq_indent:
            break
        if indent > seq_indent:
            raise YAMLParseError(f"Unexpected indentation in sequence at line {idx + 1}")
        content = _strip_comment(raw).strip()
        if not (content == "-" or content.startswith("- ")):
            break

        rest = content[1:].strip()
        if not rest:
            child, idx = _parse_node(lines, idx + 1, seq_indent + 1)
            items.append(child)
            continue

        if rest in (">", ">-", "|", "|-"):
            val, idx = _parse_block_scalar(lines, idx + 1, seq_indent, rest)
            items.append(val)
            continue

        sep = _find_key_value_sep(rest)
        if sep != -1:
            # Mapping item inline after `- `
            key = str(_parse_scalar(rest[:sep].strip()))
            val_part = rest[sep + 1 :].strip()
            item_indent = seq_indent + 2
            item_map: Dict[str, Any] = {}
            if val_part in (">", ">-", "|", "|-"):
                item_map[key], idx = _parse_block_scalar(lines, idx + 1, item_indent, val_part)
            elif val_part:
                item_map[key] = _parse_scalar(val_part)
                idx += 1
            else:
                item_map[key], idx = _parse_node(lines, idx + 1, item_indent + 1)

            # Parse any additional keys belonging to this mapping item
            nxt = _next_significant(lines, idx)
            if nxt < n:
                nxt_indent = len(lines[nxt]) - len(lines[nxt].lstrip(" "))
                nxt_content = _strip_comment(lines[nxt]).strip()
                if nxt_indent >= item_indent and not (
                    nxt_content == "-" or nxt_content.startswith("- ")
                ):
                    extra, idx = _parse_mapping(lines, nxt, nxt_indent)
                    item_map.update(extra)
            items.append(item_map)
        else:
            items.append(_parse_scalar(rest))
            idx += 1

    return items, idx


def _parse_mapping(lines: List[str], idx: int, map_indent: int) -> Tuple[Dict[str, Any], int]:
    mapping: Dict[str, Any] = {}
    n = len(lines)
    while idx < n:
        idx = _next_significant(lines, idx)
        if idx >= n:
            break
        raw = lines[idx]
        indent = len(raw) - len(raw.lstrip(" "))
        if indent < map_indent:
            break
        if indent > map_indent:
            raise YAMLParseError(f"Unexpected indentation at line {idx + 1}")
        content = _strip_comment(raw).strip()
        if content == "-" or content.startswith("- "):
            break

        sep = _find_key_value_sep(content)
        if sep == -1:
            raise YAMLParseError(f"Expected 'key: value' mapping entry at line {idx + 1}: {content!r}")
        key = str(_parse_scalar(content[:sep].strip()))
        val_part = content[sep + 1 :].strip()

        if val_part in (">", ">-", "|", "|-"):
            mapping[key], idx = _parse_block_scalar(lines, idx + 1, map_indent, val_part)
        elif val_part:
            mapping[key] = _parse_scalar(val_part)
            idx += 1
        else:
            nxt = _next_significant(lines, idx + 1)
            if nxt >= n:
                mapping[key] = None
                idx = nxt
            else:
                nxt_indent = len(lines[nxt]) - len(lines[nxt].lstrip(" "))
                nxt_content = _strip_comment(lines[nxt]).strip()
                if nxt_indent > map_indent:
                    mapping[key], idx = _parse_node(lines, nxt, nxt_indent)
                elif nxt_indent == map_indent and (
                    nxt_content == "-" or nxt_content.startswith("- ")
                ):
                    # Allow zero-indented sequence under a mapping key
                    mapping[key], idx = _parse_sequence(lines, nxt, nxt_indent)
                else:
                    mapping[key] = None
                    idx = nxt

    return mapping, idx


def loads(text: str) -> Any:
    """Parse a YAML subset document into Python dicts, lists, and scalars."""
    lines = text.splitlines()
    start = _next_significant(lines, 0)
    if start >= len(lines):
        return {}
    node, _ = _parse_node(lines, start, 0)
    return node
