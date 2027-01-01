import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nova.core import OPS
from nova.catalog import build_catalog


class OperationPassportGenerationTests(unittest.TestCase):
    def test_passports_cover_every_core_operation_once(self):
        path = ROOT / "docs" / "operation-passports.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        names = [item["name"] for item in payload["operations"]]
        self.assertEqual(names, sorted(OPS))
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(payload["source"]["core_operation_count"], len(OPS))
        self.assertEqual(payload["format"], "nova.operation-passports/0.1")

    def test_passports_match_the_operation_catalog_signatures(self):
        passports = json.loads((ROOT / "docs" / "operation-passports.json").read_text(encoding="utf-8"))
        catalog = build_catalog()
        by_name = {item["name"]: item for item in passports["operations"]}
        self.assertEqual(set(by_name), {item["name"] for item in catalog["operations"]})
        for operation in catalog["operations"]:
            passport = by_name[operation["name"]]
            self.assertEqual([x["name"] for x in passport["inputs"]], operation["inputs"])
            self.assertEqual([x["type"] for x in passport["inputs"]], operation["input_types"])
            self.assertEqual(passport["output"], operation["output"])
            self.assertEqual(passport["version"], 1)

    def test_core_executors_cover_the_registered_operation_table(self):
        passports = json.loads((ROOT / "docs" / "operation-passports.json").read_text(encoding="utf-8"))
        for item in passports["operations"]:
            self.assertTrue(item["backends"]["validator"]["supported"], item["name"])
            self.assertTrue(item["backends"]["interpreter"]["supported"], item["name"])
            self.assertTrue(item["backends"]["python"]["supported"], item["name"])
        self.assertEqual(passports["backend_operation_counts"]["validator"], len(OPS))
        self.assertEqual(passports["backend_operation_counts"]["interpreter"], len(OPS))
        self.assertEqual(passports["backend_operation_counts"]["python"], len(OPS))

    def test_limited_backends_report_unsupported_operations_explicitly(self):
        passports = json.loads((ROOT / "docs" / "operation-passports.json").read_text(encoding="utf-8"))
        by_name = {item["name"]: item for item in passports["operations"]}
        self.assertFalse(by_name["core.file.read.bytes"]["backends"]["browser"]["supported"])
        self.assertFalse(by_name["core.file.read.bytes"]["backends"]["wasm"]["supported"])
        self.assertFalse(by_name["core.f64m.matmul"]["backends"]["wasm"]["supported"])
        self.assertTrue(by_name["core.f64m.transpose"]["backends"]["wasm"]["supported"])
        self.assertIn("f64[]", by_name["core.f64m.transpose"]["backends"]["wasm"]["type_subset"])
        self.assertEqual(passports["backend_operation_counts"]["wasm"], 47)
        self.assertEqual(passports["source"]["wasm_operation_count"], 54)
        for name in ("core.net.tcp.echo", "core.async.map", "core.concurrent.map",
                     "core.db.sqlite.roundtrip", "core.platform.info"):
            self.assertFalse(by_name[name]["backends"]["browser"]["supported"], name)
            self.assertFalse(by_name[name]["backends"]["wasm"]["supported"], name)
            self.assertFalse(by_name[name]["backends"]["native_c11"]["supported"], name)
        self.assertTrue(by_name["core.f64m.matmul"]["backends"]["browser"]["supported"])
        self.assertTrue(by_name["core.i32.add.checked"]["backends"]["native_c11"]["supported"])
        self.assertFalse(by_name["core.f64.add"]["backends"]["native_c11"]["supported"])
        self.assertEqual(
            by_name["core.bool.select"]["backends"]["native_c11"]["type_subset"],
            ["bool", "i32"],
        )

    def test_generated_matrix_contains_the_live_operation_rows(self):
        matrix = (ROOT / "docs" / "support-matrix.md").read_text(encoding="utf-8")
        self.assertIn("BEGIN GENERATED OPERATION PASSPORTS", matrix)
        self.assertIn("core.i32.add.checked", matrix)
        self.assertIn("core.file.read.bytes", matrix)
        self.assertIn("core.f64m.matmul", matrix)
        self.assertIn("not a claim of cross-backend semantic equivalence", matrix)

    def test_text_frequency_passports_declare_resource_limits_and_unsupported_backends(self):
        payload = json.loads((ROOT / "docs" / "operation-passports.json").read_text(encoding="utf-8"))
        by_name = {item["name"]: item for item in payload["operations"]}
        token = by_name["core.text.token.frequency"]
        ngram = by_name["core.text.ngram.frequency"]
        self.assertEqual(token["domain"], "text")
        self.assertEqual(ngram["domain"], "text")
        for operation in (token, ngram):
            self.assertTrue(operation["backends"]["validator"]["supported"])
            self.assertTrue(operation["backends"]["interpreter"]["supported"])
            self.assertTrue(operation["backends"]["python"]["supported"])
            self.assertFalse(operation["backends"]["browser"]["supported"])
            self.assertFalse(operation["backends"]["wasm"]["supported"])
            self.assertFalse(operation["backends"]["native_c11"]["supported"])
            self.assertEqual(operation["budget_limits"]["max_text_bytes"], 16 * 1024 * 1024)
            self.assertEqual(operation["budget_limits"]["max_frequency_result_bytes"], 64 * 1024 * 1024)
            self.assertEqual(operation["budget_limits"]["max_tokens"], 1_000_000)
        self.assertEqual(ngram["budget_limits"]["max_ngram_work"], 20_000_000)
        self.assertNotIn("max_ngram_work", token["budget_limits"])
        self.assertEqual(payload["backend_operation_counts"]["validator"], len(OPS))
        self.assertEqual(payload["backend_operation_counts"]["interpreter"], len(OPS))
        self.assertEqual(payload["backend_operation_counts"]["python"], len(OPS))

    def test_generation_check_is_deterministic(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "generate_support_matrix.py"), "--check"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("operation passports and support matrix are current", proc.stdout)


if __name__ == "__main__":
    unittest.main()
