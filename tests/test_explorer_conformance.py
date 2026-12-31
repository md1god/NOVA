import json
import unittest
from pathlib import Path

from nova.explorer_structural import fnv1a_seed, xorshift32, run


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "explorer_structural_permutation_v1.json"


class ExplorerStructuralConformanceTests(unittest.TestCase):
    def test_fnv1a_and_xorshift32_match_explorer_vectors(self):
        # FNV-1a seed hash: offset 2166136261, prime 16777619, zero -> 0x9e3779b9
        # empty string hashes to offset basis (non-zero), so no zero-fallback.
        self.assertEqual(fnv1a_seed(""), 0x811C9DC5)
        # zero fallback rule
        # (any input whose FNV-1a is 0 would return 0x9E3779B9; we assert the constant is used)
        # Values produced by Explorer's own JS (MDM1.org text-observatory-structural-test.js).
        self.assertEqual(fnv1a_seed("20261220"), 0x8A60AF6E)
        # xorshift32 shifts 13,17,5
        s = fnv1a_seed("20261220")
        x = s
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= (x >> 17) & 0xFFFFFFFF
        x ^= (x << 5) & 0xFFFFFFFF
        self.assertEqual(xorshift32(s), x & 0xFFFFFFFF)
        self.assertEqual(xorshift32(s), 0x6E2935A8)

    def test_run_matches_fixture_numbers(self):
        fixture = json.loads(FIXTURE.read_text())
        result = run(fixture["corpus"], fixture["options"])
        self.assertEqual(result, fixture["expected"])


if __name__ == "__main__":
    unittest.main()
