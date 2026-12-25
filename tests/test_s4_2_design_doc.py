import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "spec" / "s4-2-stream-operator-design.md"
X3_SPEC = ROOT / "docs" / "spec" / "typed-stream-tensor-contract.md"


class S42StreamOperatorDesignDocTests(unittest.TestCase):
    def test_design_doc_exists_and_is_owned_scope(self):
        self.assertTrue(SPEC.exists(), "S4-2 design doc must exist")
        self.assertTrue(X3_SPEC.exists(), "X-3 contract dependency must exist")

    def test_design_doc_declares_design_only_scope(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "S4-2",
            "design",
            "No runtime implementation",
            "No code implementation",
            "docs/spec/typed-stream-tensor-contract.md",
            "X-3",
        ]
        for needle in required:
            self.assertIn(needle, text)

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
        # live log windows / windowed framing
        for needle in ["live log", "windowed", "window", "step"]:
            self.assertIn(needle.lower(), text.lower())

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


if __name__ == "__main__":
    unittest.main()
