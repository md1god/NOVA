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
            "This document reserves names and states constraints/blockers only.",
            "It does not add opcodes, registry entries, runtime handlers, schemas, parsers, or executable behavior.",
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

    def test_s1_2_baseline_and_tokenization_blocker_are_accurate(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "str` scalar already exists on main",
            "core.str.eq",
            "core.str.normalize_arabic.arabic_1",
            "S1-2/#144",
            "no frozen tokenization contract",
            "The blocker is missing tokenization/container/map/frequency-result contract (S1-4/types + C3 decisions), not absence of any string scalar.",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_scope_has_no_audio_semantic_decoding_contract(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "Audio is in scope only as numeric signal input to the FFT/filter path via the X-3/OBS boundary; no audio semantic decoding and no audio n-gram/frequency decoding contract is defined here.",
            "This contract makes no claim of audio semantic decoding and defines no audio n-gram/frequency decoding contract.",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_frequency_result_container_blocker_is_explicit(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "Frequency count/result container type (integer width + deterministic ordering/serialization)",
            "explicit integer width/type",
            "deterministic result container with defined ordering/serialization",
            "deterministic count integer width + ordering/serialization contract",
            "deterministic count integer width + container ordering/serialization contract",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_contract_doc_marks_dependencies_and_blockers(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "S1-4/types + C3 decisions",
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

    def test_fail_closed_not_registered_and_no_runtime_handlers(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "Any unknown/undeclared operation name or version MUST fail closed (ADR-0024 / C11).",
            "Names are reserved only; no executable version assigned.",
            "No runtime handlers/registry/dispatch/schema/code changes in this slice.",
            "No implementation is implied.",
            "NOT registered and have no executable version.",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_obs_boundary_raw_measurements_only(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "OBS `raw`/`measurements` numeric extraction remains the X-3 fail-closed boundary for signal data only.",
            "numeric audio/measurement series may be sourced only through the X-3 OBS extraction boundary (`NOVA-OBS-ARCHIVE/0.1`, `source.path` under `raw` or `measurements`, finite `f64[]`).",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_contract_doc_keeps_safety_boundaries(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "No numeric payload carries universal semantic meaning",
            "No silent coercion",
            "deterministic",
            "No silent coercion, truncation, normalization, NaN/Inf substitution, implicit dtype/rank conversion, implicit padding, or implicit windowing.",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_no_utf8_bom(self):
        data = SPEC.read_bytes()
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"), "S3-1 spec must not have UTF-8 BOM")


if __name__ == "__main__":
    unittest.main()
