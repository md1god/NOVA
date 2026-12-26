import copy
import json
import unittest

from nova.archive import (
    execute_archive_graph,
    finding_to_archive,
    observation_data_digest,
    receipt_to_archive,
    replay_archive_finding,
)
from nova.errors import NovaError
from nova.experiment import (
    EXPERIMENT_FORMAT,
    FINDING_FORMAT,
    canonical_digest,
    derive_finding,
)
from nova.obs import read_archive
from nova.text import parse_text

MODULE = parse_text("""module archive_stats
graph main {
 input x: f64[]
 input y: f64[]
 permutations: i32 = const 999
 seed: i32 = const 42
 p_diff: f64 = core.stats.permutation_test.mean_diff(x: x, y: y, permutations: permutations, seed: seed)
 p_corr: f64 = core.stats.permutation_test.corr(x: x, y: y, permutations: permutations, seed: seed)
 out p_diff = p_diff
 out p_corr = p_corr
}
""")


def base_archive():
    return {
        "format": "NOVA-OBS-ARCHIVE/0.1",
        "formatVersion": 1,
        "producer": {
            "name": "NOVA",
            "repository": "https://github.com/md1god/NOVA",
            "adapter": "test",
        },
        "project": {"id": "p1", "name": "replay test"},
        "exportedAt": "2026-12-25T18:00:00Z",
        "recordCount": 1,
        "observations": [{
            "id": "obs-1",
            "format": "NOVA-OBS/0.1",
            "kind": "observation",
            "modality": ["electrical"],
            "title": "Two paired samples",
            "observedAt": "2026-12-25T17:00:00Z",
            "source": {"sensor": "test"},
            "conditions": {},
            "raw": {
                "x": [1.0, 2.0, 3.0, 4.0, 5.0],
                "y": [2.0, 4.5, 5.5, 8.5, 10.0],
            },
            "measurements": {},
            "hypothesis": None,
            "analysis": None,
            "references": [],
            "tags": [],
            "limitations": [],
            "provenance": {},
        }],
        "compatibility": {"novaCoreGraph": False, "note": "data archive"},
    }


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def experiment_doc(alpha=0.05, correction="bonferroni"):
    return {
        "format": EXPERIMENT_FORMAT,
        "experimentId": "exp-archive-001",
        "hypothesis": "The shifted sample has a nonzero mean difference and positive correlation.",
        "nullModel": {
            "kind": "exchangeability",
            "description": "Sample labels are exchangeable under the null.",
        },
        "preregistration": {
            "alpha": alpha,
            "test": "seeded two-sided permutation tests",
            "permutations": 999,
            "seed": 42,
        },
        "data": [{
            "id": "obs-1",
            "sha256": observation_data_digest(base_archive()["observations"][0]),
            "reference": "archive record obs-1",
        }],
        "family": {
            "comparisons": [
                {"id": "mean-diff", "description": "mean difference"},
                {"id": "corr", "description": "Pearson correlation"},
            ],
            "correction": correction,
        },
    }


def build_archived_finding(alpha=0.05, correction="bonferroni", module=None, data_sha=None):
    archive_bytes = encode(base_archive())
    execution = execute_archive_graph(
        archive_bytes, module or MODULE, "obs-1",
        {
            "x": {"path": ["raw", "x"], "shape": [5]},
            "y": {"path": ["raw", "y"], "shape": [5]},
        },
    )
    exported = receipt_to_archive(
        archive_bytes, execution, "Archived statistics receipt", "2026-12-25T18:10:00Z",
    )
    record_id = read_archive(exported)["observations"][-1]["id"]
    experiment = experiment_doc(alpha=alpha, correction=correction)
    if data_sha:
        experiment["data"][0]["sha256"] = data_sha
    result = execution["receipt"]["result"]
    finding = derive_finding(experiment, {
        "mean-diff": result["p_diff"],
        "corr": result["p_corr"],
    })
    bindings = {
        "mean-diff": {"recordId": record_id, "path": ["p_diff"]},
        "corr": {"recordId": record_id, "path": ["p_corr"]},
    }
    return exported, experiment, finding, bindings, record_id


class ArchiveFindingReplayTests(unittest.TestCase):
    def test_archive_only_replay_reproduces_identical_finding(self):
        exported, experiment, finding, bindings, _ = build_archived_finding()
        self.assertEqual(finding["status"], "supported")
        archive_bytes = finding_to_archive(
            exported, experiment, finding, bindings,
            "Published finding", "2026-12-25T18:20:00Z",
        )
        archived = read_archive(archive_bytes)["observations"][-1]
        self.assertEqual(archived["kind"], "nova-experiment-finding")
        replayed = replay_archive_finding(archive_bytes, archived["id"])
        self.assertEqual(replayed["finding"], finding)
        self.assertEqual(replayed["experiment"], experiment)
        self.assertEqual(replayed["digest"], canonical_digest(finding))

    def test_no_significant_result_is_inconclusive_not_refuted(self):
        exported, experiment, finding, bindings, _ = build_archived_finding(alpha=0.0001)
        self.assertEqual(finding["status"], "inconclusive")
        archive_bytes = finding_to_archive(
            exported, experiment, finding, bindings,
            "Inconclusive finding", "2026-12-25T18:21:00Z",
        )
        archived = read_archive(archive_bytes)["observations"][-1]
        replayed = replay_archive_finding(archive_bytes, archived["id"])
        self.assertEqual(replayed["finding"], finding)

    def test_export_and_replay_fail_closed_on_finding_mismatch(self):
        exported, experiment, finding, bindings, _ = build_archived_finding()
        bad = copy.deepcopy(finding)
        bad["status"] = "refuted"
        with self.assertRaises(NovaError):
            finding_to_archive(
                exported, experiment, bad, bindings,
                "Bad finding", "2026-12-25T18:22:00Z",
            )
        bad = copy.deepcopy(finding)
        bad["evidence"]["tests"][0]["pValue"] += 0.01
        bad["evidence"]["tests"][0]["correctedPValue"] += 0.02
        with self.assertRaises(NovaError):
            finding_to_archive(
                exported, experiment, bad, bindings,
                "Bad evidence", "2026-12-25T18:22:00Z",
            )

    def test_replay_fails_closed_when_archived_finding_or_receipt_is_tampered(self):
        exported, experiment, finding, bindings, _ = build_archived_finding()
        archive_bytes = finding_to_archive(
            exported, experiment, finding, bindings,
            "Published finding", "2026-12-25T18:23:00Z",
        )
        archived = read_archive(archive_bytes)["observations"][-1]
        tampered = json.loads(archive_bytes.decode("utf-8"))
        tampered["observations"][-1]["analysis"]["finding"]["evidence"]["tests"][0]["pValue"] = 0.5
        with self.assertRaises(NovaError):
            replay_archive_finding(encode(tampered), archived["id"])

        tampered = json.loads(archive_bytes.decode("utf-8"))
        tampered["observations"][-1]["provenance"]["findingDigest"] = "0" * 64
        with self.assertRaises(NovaError):
            replay_archive_finding(encode(tampered), archived["id"])

        tampered = json.loads(archive_bytes.decode("utf-8"))
        receipt_record = next(
            item for item in tampered["observations"]
            if item["id"] == bindings["mean-diff"]["recordId"]
        )
        receipt_record["analysis"]["receipt"]["result"]["p_diff"] = 0.5
        with self.assertRaises(NovaError):
            replay_archive_finding(encode(tampered), archived["id"])

    def test_same_test_node_cannot_count_twice_through_output_aliases(self):
        module = copy.deepcopy(MODULE)
        module["graphs"][0]["outputs"]["p_diff_alias"] = "p_diff.value"
        archive_bytes = encode(base_archive())
        execution = execute_archive_graph(
            archive_bytes, module, "obs-1",
            {
                "x": {"path": ["raw", "x"], "shape": [5]},
                "y": {"path": ["raw", "y"], "shape": [5]},
            },
        )
        exported = receipt_to_archive(
            archive_bytes, execution, "Aliased result receipt", "2026-12-25T18:28:00Z",
        )
        record_id = read_archive(exported)["observations"][-1]["id"]
        experiment = experiment_doc()
        experiment["family"]["comparisons"] = [
            {"id": "mean-diff", "description": "first alias"},
            {"id": "mean-diff-alias", "description": "second alias"},
        ]
        p_value = execution["receipt"]["result"]["p_diff"]
        finding = derive_finding(experiment, {
            "mean-diff": p_value,
            "mean-diff-alias": p_value,
        })
        bindings = {
            "mean-diff": {"recordId": record_id, "path": ["p_diff"]},
            "mean-diff-alias": {"recordId": record_id, "path": ["p_diff_alias"]},
        }
        with self.assertRaisesRegex(NovaError, "one test result cannot serve two comparisons"):
            finding_to_archive(
                exported, experiment, finding, bindings,
                "Duplicate producer aliases", "2026-12-25T18:29:00Z",
            )

    def test_export_and_replay_reject_bad_bindings_and_duplicates(self):
        exported, experiment, finding, bindings, record_id = build_archived_finding()
        for bad_bindings in (
            {"mean-diff": bindings["mean-diff"]},
            {"mean-diff": {"recordId": record_id, "path": ["missing"]},
             "corr": bindings["corr"]},
            {"mean-diff": {"recordId": record_id, "path": ["p_diff"], "extra": 1},
             "corr": bindings["corr"]},
            {"mean-diff": {"recordId": "obs-1", "path": ["raw"]},
             "corr": bindings["corr"]},
        ):
            with self.subTest(bad_bindings=bad_bindings), self.assertRaises(NovaError):
                finding_to_archive(
                    exported, experiment, finding, bad_bindings,
                    "Bad bindings", "2026-12-25T18:24:00Z",
                )
        archive_bytes = finding_to_archive(
            exported, experiment, finding, bindings,
            "Published finding", "2026-12-25T18:25:00Z",
        )
        with self.assertRaises(NovaError):
            finding_to_archive(
                archive_bytes, experiment, finding, bindings,
                "Duplicate finding", "2026-12-25T18:26:00Z",
            )
        with self.assertRaises(NovaError):
            finding_to_archive("not bytes", experiment, finding, bindings, "x", "y")
        with self.assertRaises(NovaError):
            replay_archive_finding(archive_bytes, "missing-record-id")

    def test_unreviewed_and_refuted_findings_are_unsupported_for_replay(self):
        exported, experiment, finding, bindings, _ = build_archived_finding()
        for status in ("unreviewed", "refuted"):
            bad = copy.deepcopy(finding)
            bad["status"] = status
            with self.subTest(status=status), self.assertRaises(NovaError):
                finding_to_archive(
                    exported, experiment, bad, bindings,
                    "Unsupported status", "2026-12-25T18:27:00Z",
                )

    def assert_not_evidence(self, message, **changes):
        exported, experiment, finding, bindings, _ = build_archived_finding(**changes)
        with self.assertRaisesRegex(NovaError, message):
            finding_to_archive(exported, experiment, finding, bindings, "x", "2026-12-26T00:00:00Z")

    def test_constants_are_not_evidence(self):
        fake = parse_text("""module fake
graph main {
 input x: f64[]
 input y: f64[]
 p: f64 = const 0.001
 out p_diff = p
 out p_corr = p
}
""")
        self.assert_not_evidence("statistics test", module=fake)

    def test_data_digest_must_match_the_observation(self):
        self.assert_not_evidence("preregistered data", data_sha="a" * 64)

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
        self.assert_not_evidence("bound from the archived observation", module=parse_text(text))

    def test_seed_must_match_the_preregistration(self):
        other = copy.deepcopy(MODULE)
        next(n for n in other["graphs"][0]["nodes"] if n["id"] == "seed")["attributes"]["value"] = 7
        self.assert_not_evidence("seed differs", module=other)

    def test_one_result_cannot_serve_two_comparisons(self):
        exported, experiment, _, bindings, _ = build_archived_finding()
        bindings["corr"] = bindings["mean-diff"]
        p = read_archive(exported)["observations"][-1]["analysis"]["receipt"]["result"]["p_diff"]
        finding = derive_finding(experiment, {"mean-diff": p, "corr": p})
        with self.assertRaisesRegex(NovaError, "two comparisons"):
            finding_to_archive(exported, experiment, finding, bindings, "x", "2026-12-26T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
