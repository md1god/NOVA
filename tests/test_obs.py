import json
import unittest
from pathlib import Path

from nova.errors import NovaError
from nova.obs import MAX_DEPTH, main, read_archive

FIXTURE = Path(__file__).parent / "fixtures" / "explorer-archive.json"


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.data = FIXTURE.read_bytes()
        self.archive = json.loads(self.data)

    def rejects(self, data=None):
        if data is None:
            data = json.dumps(self.archive).encode()
        with self.assertRaises(NovaError):
            read_archive(data)

    def test_explorer_export_reads_without_changing_values(self):
        self.assertEqual(read_archive(self.data), self.archive)
        self.assertEqual(main([str(FIXTURE)]), 0)

    def test_envelope_violations(self):
        for key, value in (("format", "x"), ("formatVersion", True), ("recordCount", 9),
                           ("observations", {}), ("extra", 1),
                           ("compatibility", {"novaCoreGraph": True, "note": "n"})):
            with self.subTest(key=key):
                self.setUp()
                self.archive[key] = value
                self.rejects()

    def test_record_violations(self):
        deep: object = 0
        for _ in range(MAX_DEPTH + 1):
            deep = [deep]
        for key, value in (("format", "x"), ("title", ""), ("tags", [1]), ("extra", 1),
                           ("raw", deep), ("raw", {"huge_integer": 10 ** 400}),
                           ("raw", "a" * (1024 * 1024))):
            with self.subTest(key=key):
                self.setUp()
                self.archive["observations"][0][key] = value
                self.rejects()

    def test_record_depth_limit_is_inclusive(self):
        deep: object = 0
        for _ in range(MAX_DEPTH):
            deep = [deep]
        self.archive["observations"][0]["raw"] = deep
        self.assertEqual(read_archive(json.dumps(self.archive).encode()), self.archive)

    def test_missing_provenance_and_duplicate_id(self):
        del self.archive["observations"][0]["provenance"]
        self.rejects()
        self.setUp()
        self.archive["observations"][1]["id"] = self.archive["observations"][0]["id"]
        self.rejects()

    def test_hostile_json(self):
        for data in (b"", b"\xff", b"[" * 100_000, b'{"a":1,"a":2}', b'{"__proto__":1}',
                     b'{"a":NaN}', b'{"a":1e999}', b'{"a":' + b"9" * 400 + b"}",
                     b'{"a":' + b"9" * 10_000 + b"}"):
            with self.subTest(data=data[:20]):
                self.rejects(data)


if __name__ == "__main__":
    unittest.main()
