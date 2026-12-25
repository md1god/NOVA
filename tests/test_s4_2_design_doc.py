import json
import math
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "spec" / "s4-2-stream-operator-design.md"
X3_SPEC = ROOT / "docs" / "spec" / "typed-stream-tensor-contract.md"

VECTOR_MARKER = "```json name=s4-2-boundary-vectors"


def _extract_vector_block(text: str) -> dict:
    start = text.find(VECTOR_MARKER)
    if start == -1:
        raise AssertionError("missing s4-2 boundary vector JSON block marker")
    start = text.find("\n", start)
    end = text.find("```", start + 1)
    if end == -1:
        raise AssertionError("missing closing fence for s4-2 boundary vector JSON block")
    return json.loads(text[start:end])


def _is_neg_zero(value: object) -> bool:
    return isinstance(value, float) and value == 0.0 and math.copysign(1.0, value) < 0.0


def _is_pos_zero(value: object) -> bool:
    return isinstance(value, float) and value == 0.0 and math.copysign(1.0, value) > 0.0


class S42StreamOperatorDesignDocTests(unittest.TestCase):
    def test_design_doc_exists_and_is_owned_scope(self):
        self.assertTrue(SPEC.exists(), "S4-2 design doc must exist")
        self.assertTrue(X3_SPEC.exists(), "X-3 contract dependency must exist")

    def test_design_doc_declares_design_only_scope(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "S4-2",
            "design-only",
            "Draft design/spec slice only",
            "No runtime implementation",
            "No code implementation",
            "No DONE/complete/frozen claim",
            "docs/spec/typed-stream-tensor-contract.md",
            "X-3",
        ]
        for needle in required:
            self.assertIn(needle, text)
        lowered = text.lower()
        for forbidden in ["status: done", "status: complete", "status: frozen", "implemented and stable"]:
            self.assertNotIn(forbidden, lowered)

    def test_design_doc_defines_exact_window_aggregate_ops(self):
        text = SPEC.read_text(encoding="utf-8")
        required_ops = [
            "core.stream.f64.window.mean",
            "core.stream.f64.window.sum",
            "core.stream.f64.window.min",
            "core.stream.f64.window.max",
        ]
        for op in required_ops:
            self.assertIn(op, text)
        for needle in ["live log", "windowed", "window", "step"]:
            self.assertIn(needle.lower(), text.lower())
        # min/max are an S4-2 extension; X-3 reserved mean/sum only.
        self.assertIn("X-3 reserved `core.stream.f64.window.mean` and `core.stream.f64.window.sum`", text)
        self.assertIn("S4-2 extends that reserved-name set with `core.stream.f64.window.min` and `core.stream.f64.window.max`", text)
        self.assertIn("min/max are NOT reserved by X-3 itself", text)

    def test_design_doc_covers_typing_determinism_limits_obs_compat(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "series:f64[]",
            "window:i32",
            "step:i32",
            "f64[]",
            "deterministic",
            "pure",
            "fail closed",
            "max_window",
            "max_tensor_cells",
            "max_array_length",
            "non-finite",
            "NOVA-OBS-ARCHIVE/0.1",
            "nova.tensor-descriptor/0.1",
            "source.path",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_design_doc_pins_numeric_and_validation_rules(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "math.fsum`-equivalent summation over the window values",
            "one IEEE-754 binary64 division with roundTiesToEven",
            "Result MUST be finite; non-finite result (e.g. overflow) MUST fail closed",
            "IEEE-754 totalOrder signed-zero distinction",
            "`-0.0` is less than `+0.0`",
            "`+0.0` is greater than `-0.0`",
            "Validation and evaluation order (fail closed)",
            "Operation identity",
            "Input typing/arity",
            "Parameter range",
            "Series domain/finitemess",
            "Length/limit/index checks",
            "Output limit",
            "Computation",
            "MUST be overflow-safe (checked wide integer or equivalent) and MUST fail closed on overflow/wrap",
            "window > len(series)` => reject (no partial window)",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_design_doc_records_blocked_dependencies(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "runtime implementation",
            "S4-3",
            "S6-1",
            "blocked",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_design_doc_keeps_obs_meaning_boundary(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "No numeric payload carries universal semantic meaning",
            "No silent coercion",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_boundary_vectors_block_is_present_and_structured(self):
        text = SPEC.read_text(encoding="utf-8")
        vectors = _extract_vector_block(text)
        self.assertEqual(vectors.get("format"), "nova-s4-2-boundary-vectors/0.1")

        oracle = vectors["oracle"]
        for key in ["sum", "mean", "min", "max", "validation_order"]:
            self.assertIn(key, oracle)
        self.assertEqual(
            oracle["validation_order"],
            [
                "op_identity",
                "input_typing_arity",
                "parameter_range",
                "series_domain_finiteness",
                "length_limit_index_checks",
                "output_limit",
                "compute",
            ],
        )
        self.assertIn("math.fsum", oracle["sum"])
        self.assertIn("roundTiesToEven", oracle["mean"])
        self.assertIn("-0.0 < +0.0", oracle["min"])
        self.assertIn("+0.0 > -0.0", oracle["max"])

        accepted = vectors["accepted"]
        rejected = vectors["rejected"]
        self.assertGreaterEqual(len(accepted), 6)
        self.assertGreaterEqual(len(rejected), 10)

        accepted_ids = {case["id"] for case in accepted}
        for required_id in [
            "representative_window2_step1",
            "window1_step1_identity",
            "step_gt1_last_full_window_boundary",
            "step_gt1_no_partial_tail",
            "mean_sum_fsum_rounding_pin",
            "signed_zero_total_order",
        ]:
            self.assertIn(required_id, accepted_ids)

        rejected_ids = {case["id"] for case in rejected}
        for required_id in [
            "empty_series",
            "window_lt_1",
            "step_lt_1",
            "window_gt_len_series",
            "nonfinite_nan",
            "nonfinite_pos_inf",
            "unknown_op_version",
            "obs_path_outside_raw_measurements",
            "output_count_over_max_array_length",
            "index_overflow_fail_closed",
        ]:
            self.assertIn(required_id, rejected_ids)

        # Validate accepted case shapes and a few pinned numeric expectations.
        by_id = {case["id"]: case for case in accepted}
        rep = by_id["representative_window2_step1"]
        self.assertEqual(rep["window"], 2)
        self.assertEqual(rep["step"], 1)
        self.assertEqual(rep["expect"]["mean"], [1.5, 2.5, 3.5])
        self.assertEqual(rep["expect"]["sum"], [3.0, 5.0, 7.0])

        rounding = by_id["mean_sum_fsum_rounding_pin"]
        self.assertEqual(rounding["expect"]["sum"], [0.30000000000000004])
        self.assertEqual(rounding["expect"]["mean"], [0.15000000000000002])

        signed = by_id["signed_zero_total_order"]
        self.assertTrue(_is_neg_zero(signed["series"][0]))
        self.assertTrue(_is_pos_zero(signed["series"][1]))
        self.assertTrue(_is_neg_zero(signed["expect"]["min"][0]))
        self.assertTrue(_is_pos_zero(signed["expect"]["max"][0]))
        self.assertTrue(_is_pos_zero(signed["expect"]["sum"][0]))
        self.assertTrue(_is_pos_zero(signed["expect"]["mean"][0]))

        # Rejected cases must name fail-closed error categories/conditions.
        rej_by_id = {case["id"]: case for case in rejected}
        self.assertEqual(rej_by_id["unknown_op_version"]["error"], "UNKNOWN_OPERATION_OR_VERSION")
        self.assertEqual(rej_by_id["obs_path_outside_raw_measurements"]["source_path"], ["hypothesis", "note"])
        self.assertEqual(rej_by_id["output_count_over_max_array_length"]["error"], "LIMIT_EXCEEDED")
        self.assertIn("overflow", rej_by_id["index_overflow_fail_closed"]["note"].lower())


if __name__ == "__main__":
    unittest.main()
