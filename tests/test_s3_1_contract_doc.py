import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "spec" / "s3-1-fft-filter-ngram-contract.md"
X3_SPEC = ROOT / "docs" / "spec" / "typed-stream-tensor-contract.md"


class S31FftFilterNgramContractDocTests(unittest.TestCase):
    def test_contract_doc_exists_and_depends_on_existing_contracts(self):
        self.assertTrue(SPEC.exists(), "S3-1 contract doc must exist")
        self.assertTrue(X3_SPEC.exists(), "X-3 typed stream/tensor contract must exist")

    def test_contract_doc_declares_scope_and_no_implementation(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "S3-1",
            "No implementation yet",
            "No runtime implementation",
            "no code implementation",
            "fail closed",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_contract_doc_is_grounded_in_adrs(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "ADR-0016",
            "C3",
            "ADR-0024",
            "C11",
            "ADR-0023",
            "C10",
            "ADR-0028",
            "transcendental",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_contract_doc_covers_fft_filter_and_ngram_frequency(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "FFT",
            "filter",
            "n-gram",
            "frequency",
            "core.signal.f64.fft",
            "core.signal.f64.ifft",
            "core.signal.f64.fir_filter",
            "core.text.ngram.frequency",
            "core.text.token.frequency",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_contract_doc_marks_dependencies_and_blockers(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "S1-4/types",
            "transcendental policy",
            "blocked",
            "complex",
            "No implementation yet",
            "S4-2",
            "NOVA-OBS-ARCHIVE/0.1",
            "nova.tensor-descriptor/0.1",
            "docs/spec/typed-stream-tensor-contract.md",
            "f64[]",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_contract_doc_keeps_safety_boundaries(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "No numeric payload carries universal semantic meaning",
            "No silent coercion",
            "deterministic",
        ]
        for needle in required:
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
