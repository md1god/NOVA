import json
import tempfile
import unittest
from pathlib import Path

from nova import incremental
from nova.incremental import IncrementalChecker, check_key, implementation_stamp, validate_file

ROOT = Path(__file__).resolve().parents[1]
GOOD = ROOT / "conformance" / "valid" / "arith-add-sub-mul.nova"
BAD = ROOT / "conformance" / "invalid" / "adjusted-only-derived-raw-p.nova"


class IncrementalVerificationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.cache = self.dir / "cache"

    def corpus(self):
        return sorted((ROOT / "conformance" / "valid").glob("*.nova"))[:12] + \
            sorted((ROOT / "conformance" / "invalid").glob("*.nova"))[:12]

    def test_second_run_hits_and_equals_first(self):
        first = IncrementalChecker(self.cache)
        result, hit = first.run("validate", GOOD, validate_file)
        self.assertFalse(hit)
        second = IncrementalChecker(self.cache)
        again, hit = second.run("validate", GOOD, validate_file)
        self.assertTrue(hit)
        self.assertEqual(result, again)

    def test_cache_equals_full_run_on_the_whole_sample(self):
        files = self.corpus()
        self.assertGreater(len(files), 10)
        warm = IncrementalChecker(self.cache)
        for path in files:
            warm.run("validate", path, validate_file)
        cached = IncrementalChecker(self.cache)
        full = IncrementalChecker(self.cache, force=True)
        for path in files:
            a, hit = cached.run("validate", path, validate_file)
            b, forced_hit = full.run("validate", path, validate_file)
            self.assertTrue(hit)
            self.assertFalse(forced_hit)
            self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(cached.audit("validate", files, validate_file, sample=len(files), seed=3), [])

    def test_a_failure_stays_a_failure_after_caching(self):
        checker = IncrementalChecker(self.cache)
        first, _ = checker.run("validate", BAD, validate_file)
        second, hit = IncrementalChecker(self.cache).run("validate", BAD, validate_file)
        self.assertTrue(hit)
        self.assertEqual(first, second)
        self.assertFalse(second["ok"])
        self.assertEqual(second["error"]["code"], "nova.validation.error")

    def test_changed_content_options_kind_or_stamp_change_the_key(self):
        stamp = "s"
        base = check_key("validate", b"abc", {"x": 1}, stamp)
        self.assertNotEqual(base, check_key("validate", b"abd", {"x": 1}, stamp))
        self.assertNotEqual(base, check_key("validate", b"abc", {"x": 2}, stamp))
        self.assertNotEqual(base, check_key("conform", b"abc", {"x": 1}, stamp))
        self.assertNotEqual(base, check_key("validate", b"abc", {"x": 1}, "t"))
        self.assertEqual(base, check_key("validate", b"abc", {"x": 1}, stamp))

    def test_editing_the_file_never_returns_the_old_answer(self):
        path = self.dir / "g.json"
        calls = []

        def check(target):
            calls.append(target.read_text())
            return {"ok": True, "text": target.read_text()}

        path.write_text("one")
        checker = IncrementalChecker(self.cache)
        self.assertEqual(checker.run("t", path, check)[0]["text"], "one")
        path.write_text("two")
        result, hit = checker.run("t", path, check)
        self.assertFalse(hit)
        self.assertEqual(result["text"], "two")

    def test_a_new_implementation_stamp_invalidates_everything(self):
        path = self.dir / "g.json"
        path.write_text("x")
        IncrementalChecker(self.cache, stamp="v1").run("t", path, lambda p: {"ok": True})
        _, hit = IncrementalChecker(self.cache, stamp="v2").run("t", path, lambda p: {"ok": True})
        self.assertFalse(hit)

    def test_implementation_stamp_changes_when_a_source_file_changes(self):
        package = self.dir / "pkg"
        package.mkdir()
        (package / "a.py").write_text("x = 1\n")
        before = implementation_stamp(package)
        (package / "a.py").write_text("x = 2\n")
        self.assertNotEqual(before, implementation_stamp(package))
        self.assertEqual(implementation_stamp(package), implementation_stamp(package))

    def test_damaged_entries_are_misses_not_passes(self):
        path = self.dir / "g.json"
        path.write_text("x")
        checker = IncrementalChecker(self.cache)
        checker.run("t", path, lambda p: {"ok": False})
        key = check_key("t", b"x", None, checker.stamp)
        entry_path = checker._entry_path(key)
        entry = json.loads(entry_path.read_text())

        for damage in ("truncate", "tamper", "wrongkey", "garbage"):
            fresh = json.loads(json.dumps(entry))
            if damage == "tamper":
                fresh["result"] = {"ok": True}
                text = json.dumps(fresh)
            elif damage == "wrongkey":
                fresh["key"] = "0" * 64
                text = json.dumps(fresh)
            elif damage == "truncate":
                text = json.dumps(fresh)[:20]
            else:
                text = "\x00\x01 not json"
            entry_path.write_text(text)
            result, hit = IncrementalChecker(self.cache).run("t", path, lambda p: {"ok": False})
            self.assertFalse(hit, damage)
            self.assertEqual(result, {"ok": False}, damage)

    def test_check_that_raises_is_not_cached(self):
        path = self.dir / "g.json"
        path.write_text("x")

        def boom(target):
            raise RuntimeError("no")

        with self.assertRaises(RuntimeError):
            IncrementalChecker(self.cache).run("t", path, boom)
        _, hit = IncrementalChecker(self.cache).run("t", path, lambda p: {"ok": True})
        self.assertFalse(hit)

    def test_audit_reports_a_stale_entry(self):
        path = self.dir / "g.json"
        path.write_text("x")
        checker = IncrementalChecker(self.cache)
        checker.run("t", path, lambda p: {"v": 1})
        problems = checker.audit("t", [path], lambda p: {"v": 2}, sample=1)
        self.assertEqual(len(problems), 1)
        self.assertEqual(problems[0]["cached"], {"v": 1})
        self.assertEqual(problems[0]["fresh"], {"v": 2})

    def test_cli_second_run_is_cached_and_full_flag_forces_rerun(self):
        args = ["validate", str(GOOD), "--cache", str(self.cache)]
        self.assertEqual(incremental.main(args), 0)
        checker = IncrementalChecker(self.cache)
        self.assertTrue(checker.run("validate", GOOD, validate_file)[1])
        self.assertEqual(incremental.main(args + ["--full", "--audit", "1"]), 0)

    def test_unwritable_cache_only_costs_speed(self):
        blocker = self.dir / "file"
        blocker.write_text("not a directory")
        result, hit = IncrementalChecker(blocker / "sub").run("validate", GOOD, validate_file)
        self.assertFalse(hit)
        self.assertTrue(result["ok"])


if __name__ == "__main__":
    unittest.main()
