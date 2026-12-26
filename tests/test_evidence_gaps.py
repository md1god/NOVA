"""Regression tests: a Finding must rest on a statistics test run on the preregistered data."""
import copy
import unittest

from nova.archive import execute_archive_graph, finding_to_archive, receipt_to_archive
from nova.errors import NovaError
from nova.experiment import derive_finding
from nova.obs import read_archive
from nova.text import parse_text

from test_s4_3_finding_replay import MODULE, base_archive, encode, experiment_doc

SHAPES = {"x": {"path": ["raw", "x"], "shape": [5]}, "y": {"path": ["raw", "y"], "shape": [5]}}


class EvidenceGaps(unittest.TestCase):
    def assert_rejected(self, message, module=MODULE, data_sha=None):
        archive = encode(base_archive())
        execution = execute_archive_graph(archive, module, "obs-1", SHAPES)
        exported = receipt_to_archive(archive, execution, "receipt", "2026-12-26T00:00:00Z")
        record_id = read_archive(exported)["observations"][-1]["id"]
        experiment = experiment_doc()
        if data_sha:
            experiment["data"][0]["sha256"] = data_sha
        result = execution["receipt"]["result"]
        finding = derive_finding(experiment, {"mean-diff": result["p_diff"], "corr": result["p_corr"]})
        bindings = {"mean-diff": {"recordId": record_id, "path": ["p_diff"]},
                    "corr": {"recordId": record_id, "path": ["p_corr"]}}
        with self.assertRaisesRegex(NovaError, message):
            finding_to_archive(exported, experiment, finding, bindings, "x", "2026-12-26T00:00:00Z")

    def test_constants_are_not_evidence(self):
        fake = parse_text("module fake\ngraph main {\n input x: f64[]\n input y: f64[]\n"
                          " p: f64 = const 0.001\n out p_diff = p\n out p_corr = p\n}\n")
        self.assert_rejected("statistics test", module=fake)

    def test_data_digest_must_match_the_observation(self):
        self.assert_rejected("preregistered data", data_sha="a" * 64)

    def test_seed_must_match_the_preregistration(self):
        other = copy.deepcopy(MODULE)
        next(n for n in other["graphs"][0]["nodes"] if n["id"] == "seed")["attributes"]["value"] = 7
        self.assert_rejected("seed differs", module=other)

    def test_test_data_cannot_be_written_in_the_program(self):
        text = """module m
graph main {
 input x: f64[]
 input y: f64[]
 a: f64[] = const [1.0, 2.0, 3.0, 4.0, 5.0]
 b: f64[] = const [11.0, 12.0, 13.0, 14.0, 15.0]
 permutations: i32 = const 999
 seed: i32 = const 42
 p_diff: f64 = core.stats.permutation_test.mean_diff(x: a, y: b, permutations: permutations, seed: seed)
 p_corr: f64 = core.stats.permutation_test.corr(x: a, y: b, permutations: permutations, seed: seed)
 out p_diff = p_diff
 out p_corr = p_corr
}
"""
        self.assert_rejected("bound from the archived observation", module=parse_text(text))
