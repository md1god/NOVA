import json
import tempfile
import unittest
from pathlib import Path

from nova import incremental as inc
from nova.receipt import make_receipt, verify_receipt

ROOT = Path(__file__).resolve().parents[1] / "conformance"


class IncrementalConformanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cache = Path(self.tmp.name) / "cache"

    def _suite(self):
        root = Path(self.tmp.name) / "suite"
        for kind in ("valid", "invalid"):
            (root / kind).mkdir(parents=True)
        for source in sorted((ROOT / "valid").glob("*.nova"))[:6]:
            for path in (source, source.with_suffix(".expected.json")):
                (root / "valid" / path.name).write_bytes(path.read_bytes())
        for source in sorted((ROOT / "invalid").glob("*.nova"))[:6]:
            (root / "invalid" / source.name).write_bytes(source.read_bytes())
        return root

    def test_cached_conformance_equals_full_run(self):
        root = self._suite()
        first = inc.run_conformance(inc.IncrementalChecker(self.cache), root, "interpreter")
        second_checker = inc.IncrementalChecker(self.cache)
        second = inc.run_conformance(second_checker, root, "interpreter")
        full = inc.run_conformance(inc.IncrementalChecker(self.cache, force=True), root, "interpreter")
        self.assertEqual(first, second)
        self.assertEqual(second, full)
        self.assertEqual((second_checker.hits, second_checker.misses), (12, 0))

    def test_changed_expectation_is_never_answered_from_cache(self):
        root = self._suite()
        inc.run_conformance(inc.IncrementalChecker(self.cache), root, "interpreter")
        sidecar = sorted((root / "valid").glob("*.expected.json"))[0]
        data = json.loads(sidecar.read_text("utf-8"))
        data["result"] = {"definitely": "wrong"}
        sidecar.write_text(json.dumps(data), "utf-8")
        checker = inc.IncrementalChecker(self.cache)
        results = inc.run_conformance(checker, root, "interpreter")
        self.assertEqual([r["status"] for r in results].count("fail"), 1)
        self.assertEqual(checker.misses, 1)

    def test_backend_is_part_of_the_key(self):
        root = self._suite()
        inc.run_conformance(inc.IncrementalChecker(self.cache), root, "interpreter")
        checker = inc.IncrementalChecker(self.cache)
        inc.run_conformance(checker, root, "python")
        self.assertEqual(checker.hits, 0)

    def test_cached_receipt_replay_equals_full_and_tamper_still_fails(self):
        source = sorted((ROOT / "valid").glob("*.nova"))[0]
        expected = json.loads(source.with_suffix(".expected.json").read_text("utf-8"))
        receipt = make_receipt(source, expected.get("graph"), expected.get("inputs", {}))
        path = Path(self.tmp.name) / "r.json"
        path.write_text(json.dumps(receipt), "utf-8")
        checker = inc.IncrementalChecker(self.cache)
        first, _ = checker.run("replay", path, inc.replay_file)
        again, hit = checker.run("replay", path, inc.replay_file)
        self.assertTrue(hit)
        self.assertEqual(first, again)
        self.assertEqual(first["problems"], verify_receipt(receipt))
        receipt["result"] = {"definitely": "wrong"}
        path.write_text(json.dumps(receipt), "utf-8")
        tampered, hit = checker.run("replay", path, inc.replay_file)
        self.assertFalse(hit)
        self.assertFalse(tampered["ok"])

    def test_stamp_depends_on_runtime_environment(self):
        self.assertNotEqual(inc.implementation_stamp(environment={"node": "a"}),
                            inc.implementation_stamp(environment={"node": "b"}))


if __name__ == "__main__":
    unittest.main()
