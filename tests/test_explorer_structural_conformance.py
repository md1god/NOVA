import json
import unittest
from pathlib import Path

from nova.explorer_structural import (
    ALGORITHM,
    benjamini_hochberg,
    category_at,
    make_random,
    run,
    seed_hash,
    shuffle_map,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "explorer_structural_permutation_v1.json"


class ExplorerStructuralConformanceTests(unittest.TestCase):
    def test_seed_hash_matches_explorer_vectors(self):
        # FNV-1a offset 2166136261, prime 16777619; zero hash => 0x9e3779b9
        self.assertEqual(seed_hash("20261220"), 2321592174)
        # empty/null input: loop does not change offset (2166136261 != 0)
        self.assertEqual(seed_hash(""), 2166136261)
        self.assertEqual(seed_hash(None), 2166136261)

    def test_xorshift32_matches_explorer_sequence(self):
        rand = make_random("20261220")
        vals = [rand() for _ in range(5)]
        self.assertEqual(vals, [
            0.43031630851328373,
            0.35592920472845435,
            0.28880197438411415,
            0.11702159722335637,
            0.5204669046215713,
        ])

    def test_fisher_yates_shuffle_map_is_deterministic(self):
        rand = make_random("20261220")
        m = shuffle_map(5, rand)
        self.assertEqual(m, [2, 3, 4, 0, 1])
        self.assertEqual(sorted(m), [0, 1, 2, 3, 4])

    def test_category_at_edges(self):
        # length 5, edgeRatio 0.2 => relative 0,0.25,0.5,0.75,1
        self.assertEqual([category_at(i, 5, 0.2) for i in range(5)], [0, 1, 1, 1, 2])
        self.assertEqual(category_at(0, 1, 0.2), 1)  # length<=1 => relative 0.5

    def test_benjamini_hochberg(self):
        items = [
            {"phrase": "b", "pValue": 0.01, "qValue": 1},
            {"phrase": "a", "pValue": 0.04, "qValue": 1},
            {"phrase": "c", "pValue": 0.03, "qValue": 1},
        ]
        benjamini_hochberg(items)
        by = {i["phrase"]: i["qValue"] for i in items}
        self.assertAlmostEqual(by["b"], 0.03)
        self.assertAlmostEqual(by["c"], 0.04)
        self.assertAlmostEqual(by["a"], 0.04)

    def test_fixture_matches_explorer_js_output(self):
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(fixture["format"], "nova.explorer-structural-conformance/v1")
        self.assertEqual(fixture["source"]["algorithm"], ALGORITHM)
        got = run(fixture["input"]["corpus"], fixture["input"]["options"])
        self.assertEqual(got, fixture["expected"])

    def test_invalid_corpus_fails_closed(self):
        got = run({}, {})
        self.assertFalse(got["ok"])
        self.assertEqual(got["reason"], "invalid_corpus")


if __name__ == "__main__":
    unittest.main()