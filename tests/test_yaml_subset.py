"""Unit tests for the zero-dependency Palomar YAML subset parser."""

from __future__ import annotations

import unittest

from lean_palomar_badge.yaml_subset import YAMLParseError, loads


class TestYamlSubset(unittest.TestCase):
    def test_scalars_and_comments(self) -> None:
        src = """
# Top-level comment
schema_version: "0.4" # inline comment
title: 'Prime Number Theorem'
count: 42
ratio: 3.5
verified: true
archived: false
notes: null
anchor: doc#section
"""
        data = loads(src)
        self.assertEqual(data["schema_version"], "0.4")
        self.assertEqual(data["title"], "Prime Number Theorem")
        self.assertEqual(data["count"], 42)
        self.assertEqual(data["ratio"], 3.5)
        self.assertIs(data["verified"], True)
        self.assertIs(data["archived"], False)
        self.assertIsNone(data["notes"])
        self.assertEqual(data["anchor"], "doc#section")

    def test_nested_mappings(self) -> None:
        src = """
project:
  name: my-theorem
  metadata:
    license: Apache-2.0
    year: 2026
"""
        data = loads(src)
        self.assertEqual(data["project"]["name"], "my-theorem")
        self.assertEqual(data["project"]["metadata"]["license"], "Apache-2.0")
        self.assertEqual(data["project"]["metadata"]["year"], 2026)

    def test_folded_block_scalars(self) -> None:
        src = """
summary: >-
  First line of summary
  continues on second line.

  Second paragraph here.
description: >
  Line one
  line two
"""
        data = loads(src)
        self.assertEqual(
            data["summary"],
            "First line of summary continues on second line.\nSecond paragraph here.",
        )
        self.assertEqual(data["description"], "Line one line two\n")

    def test_literal_block_scalars(self) -> None:
        src = """
script: |-
  line a
  line b
"""
        data = loads(src)
        self.assertEqual(data["script"], "line a\nline b")

    def test_flow_lists_and_block_lists(self) -> None:
        src = """
tags: [number-theory, "algebra, basic", lean4]
authors:
  - Alice
  - Bob
"""
        data = loads(src)
        self.assertEqual(data["tags"], ["number-theory", "algebra, basic", "lean4"])
        self.assertEqual(data["authors"], ["Alice", "Bob"])

    def test_block_list_of_mappings(self) -> None:
        src = """
theorems:
  - name: thm_one
    statement: "True"
  - name: thm_two
    statement: "1 + 1 = 2"
"""
        data = loads(src)
        self.assertEqual(len(data["theorems"]), 2)
        self.assertEqual(data["theorems"][0]["name"], "thm_one")
        self.assertEqual(data["theorems"][1]["statement"], "1 + 1 = 2")

    def test_palomar_v04_formalization_yaml_sample(self) -> None:
        src = """
schema_version: "0.4"
palomar_id: "PLM-2026-001"
title: "Infinitude of Primes"
abstract: >-
  A self-contained Lean 4 formalization of Euclid's theorem
  on the infinitude of prime numbers.
keywords: [primes, number-theory]
maintainers:
  - name: liuhua
    role: author
"""
        data = loads(src)
        self.assertEqual(data["schema_version"], "0.4")
        self.assertEqual(data["palomar_id"], "PLM-2026-001")
        self.assertEqual(data["title"], "Infinitude of Primes")
        self.assertIn("Euclid's theorem on the infinitude", data["abstract"])
        self.assertEqual(data["keywords"], ["primes", "number-theory"])
        self.assertEqual(data["maintainers"][0]["name"], "liuhua")

    def test_empty_document_returns_empty_dict(self) -> None:
        self.assertEqual(loads("# only comments\n\n"), {})

    def test_invalid_mapping_raises_yaml_parse_error(self) -> None:
        with self.assertRaises(YAMLParseError):
            loads("not_a_valid_mapping_line\n")


if __name__ == "__main__":
    unittest.main()
