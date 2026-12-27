"""Keep the documented WASM scalar-u64 and control-flow subset in sync with code."""
import json
from pathlib import Path
import unittest

from nova import loops, regions, wasm

ROOT = Path(__file__).resolve().parents[1]
FEATURE_STATUS = json.loads((ROOT / "docs" / "FEATURE-STATUS.json").read_text(encoding="utf-8"))
SUPPORT_MATRIX = (ROOT / "docs" / "support-matrix.md").read_text(encoding="utf-8")
TYPE_MATRIX = (ROOT / "docs" / "TYPE-OPERATION-MATRIX.md").read_text(encoding="utf-8")


class WasmSupportDocumentationTests(unittest.TestCase):
    def test_scalar_u64_support_matches_backend_and_feature_manifest(self):
        self.assertIn("u64", wasm.SUPPORTED_TYPES)
        features = {item["id"]: item for item in FEATURE_STATUS["features"]}
        u64 = features["types.u64"]
        self.assertIn("wasm-backend", u64["executors"])
        limits = " ".join(u64["limits"])
        self.assertIn("supports scalar u64 operations", limits)
        self.assertNotIn("does not support u64", limits)
        self.assertIn("scalar `bool`, `i32`, `i64`, and `u64` operations", SUPPORT_MATRIX)
        self.assertIn("Scalar operations supported by Python/browser/WASM", TYPE_MATRIX)

    def test_u64_is_not_a_loop_or_conditional_region_state_type(self):
        self.assertNotIn("u64", loops.STATE_TYPES)
        self.assertNotIn("u64", regions.STATE_TYPES)
        support_wasm = next(line for line in SUPPORT_MATRIX.splitlines() if line.startswith("**WASM backend.**"))
        self.assertIn("u64` is not accepted as loop/region state", support_wasm)
        conditional = next(line for line in SUPPORT_MATRIX.splitlines() if line.startswith("**Conditional-region boundary.**"))
        self.assertIn("pure `bool`/`i32`/`i64` branches", conditional)
        self.assertNotIn("`u64` branches", conditional)
        self.assertIn("u64` is not a conditional-region state type", TYPE_MATRIX)

    def test_feature_manifest_records_verified_wasm_conformance_snapshot(self):
        features = {item["id"]: item for item in FEATURE_STATUS["features"]}
        scope = features["compiler.wasm-backend"]["scope"]
        self.assertIn("52074040806", scope)
        self.assertIn("97/140 supported cases", scope)
        self.assertIn("43 skipped as unsupported", scope)
        self.assertIn("0 failures", scope)


if __name__ == "__main__":
    unittest.main()
