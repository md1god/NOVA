"""S2-4 conformance target: Explorer structural permutation reference vs NOVA-side mirror.

Fixture expected values were generated from MDM1.org Explorer/research/text-observatory-structural-test.js
(algorithm text-observatory-structural-permutation-v1) on the same corpus/params/seed.
This test asserts identical numbers for same data/seed.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.explorer_structural_reference import run

ROOT = Path(__file__).resolve().parents[1]


class StructuralPermutationS24Tests(unittest.TestCase):
    def test_fixture_matches_python_mirror_exact_numbers(self):
        fixture = json.loads((ROOT / "tests/fixtures/structural-permutation-reference.json").read_text(encoding="utf-8"))
        out = run(fixture["corpus"], fixture["params"])
        self.assertEqual(out, fixture["expected"])


if __name__ == "__main__":
    unittest.main()
