import math
from pathlib import Path
import unittest

from nova.errors import NovaError
from nova.obs import read_archive
from nova.tensor import extract_numeric_path, validate_descriptor

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "explorer-archive.json"


class TensorDescriptorRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.archive = read_archive(FIXTURE.read_bytes())
        self.record = self.archive["observations"][1]

    def test_validate_rank1_and_rank2_descriptors(self):
        one = validate_descriptor({
            "format": "nova.tensor-descriptor/0.1", "dtype": "f64",
            "shape": [3], "data": [1, 2.5, -3],
            "semantics": {"kind": "stream", "label": "samples"},
        })
        self.assertEqual(one["data"], [1.0, 2.5, -3.0])
        two = validate_descriptor({
            "format": "nova.tensor-descriptor/0.1", "dtype": "f64",
            "shape": [2, 2], "data": [1, 2, 3, 4],
        })
        self.assertEqual(two["shape"], [2, 2])

    def test_rejects_shape_dtype_nonfinite_boolean_and_unknown_fields(self):
        base = {"format": "nova.tensor-descriptor/0.1", "dtype": "f64",
                "shape": [1], "data": [1.0]}
        bad = [
            {**base, "shape": [2]},
            {**base, "dtype": "f32"},
            {**base, "data": [math.inf]},
            {**base, "data": [True]},
            {**base, "extra": 1},
            {**base, "order": "column-major"},
            {**base, "shape": (1,)},
            {**base, "semantics": {"kind": []}},
        ]
        for desc in bad:
            with self.subTest(desc=desc), self.assertRaises(NovaError):
                validate_descriptor(desc)

    def test_rejects_rank_and_cell_limit_before_acceptance(self):
        with self.assertRaises(NovaError):
            validate_descriptor({"format": "nova.tensor-descriptor/0.1", "dtype": "f64",
                                 "shape": [2, 2], "data": [1, 2, 3, 4]}, max_cells=3)
        with self.assertRaises(NovaError):
            validate_descriptor({"format": "nova.tensor-descriptor/0.1", "dtype": "f64",
                                 "shape": [1, 1, 1, 1, 1], "data": [1]})

    def test_extracts_fixture_samples_with_provenance(self):
        result = extract_numeric_path(
            self.archive, self.record["id"], ["raw", "samples"], [3], label="samples"
        )
        self.assertEqual(result["data"], [0.12, -3.0, 1e-7])
        self.assertEqual(result["source"]["recordId"], self.record["id"])
        self.assertEqual(result["source"]["path"], ["raw", "samples"])

    def test_extracts_rectangular_numeric_tensor(self):
        record = {"id": "r1", "raw": {"matrix": [[1, 2], [3, 4]]}}
        archive = {"format": "NOVA-OBS-ARCHIVE/0.1", "observations": [record]}
        result = extract_numeric_path(archive, "r1", ["raw", "matrix"], [2, 2])
        self.assertEqual(result["data"], [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(result["semantics"]["kind"], "tensor")

    def test_rejects_paths_outside_raw_and_measurements(self):
        for path in (["hypothesis", "samples"], ["provenance", "samples"],
                     ["analysis", "samples"]):
            with self.subTest(path=path), self.assertRaises(NovaError):
                extract_numeric_path(self.archive, self.record["id"], path, [3])

    def test_rejects_missing_record_path_shape_and_nonfinite_values(self):
        cases = [
            (self.archive, "missing", ["raw", "samples"], [3]),
            (self.archive, self.record["id"], ["raw", "missing"], [3]),
            (self.archive, self.record["id"], ["raw", "samples"], [2]),
        ]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(NovaError):
                extract_numeric_path(*args)
        archive = {"format": "NOVA-OBS-ARCHIVE/0.1",
                   "observations": [{"id": "r2", "measurements": {"x": [1, math.nan]}}]}
        with self.assertRaises(NovaError):
            extract_numeric_path(archive, "r2", ["measurements", "x"], [2])


    def test_extracts_nested_values_by_explicit_array_path(self):
        archive = {
            "format": "NOVA-OBS-ARCHIVE/0.1",
            "observations": [{
                "id": "nested-1",
                "raw": {"channels": [{"values": [2, 4]}, {"values": [6, 8]}]},
            }],
        }
        result = extract_numeric_path(
            archive, "nested-1", ["raw", "channels", 1, "values"], [2]
        )
        self.assertEqual(result["data"], [6.0, 8.0])
        self.assertEqual(result["source"]["path"], ["raw", "channels", 1, "values"])

    def test_rejects_oversized_path_sequence_before_iteration(self):
        class OversizedPath:
            def __len__(self):
                return 33

            def __getitem__(self, index):
                raise AssertionError("oversized path must be rejected before indexing")

        archive = {
            "format": "NOVA-OBS-ARCHIVE/0.1",
            "observations": [{"id": "r", "raw": {"x": [1]}}],
        }
        with self.assertRaisesRegex(NovaError, "between 1 and 32 path tokens"):
            extract_numeric_path(archive, "r", OversizedPath(), [1])

    def test_rejects_unsafe_path_tokens_duplicate_ids_and_bad_limits(self):
        archive = {
            "format": "NOVA-OBS-ARCHIVE/0.1",
            "observations": [{"id": "r", "raw": {"x": [1]}}],
        }
        for path in (["raw", "__proto__"], ["raw", "constructor"], ["raw", -1],
                     ["raw", True], [], ["raw"] * 33):
            with self.subTest(path=path), self.assertRaises(NovaError):
                extract_numeric_path(archive, "r", path, [1])
        duplicate = {
            "format": "NOVA-OBS-ARCHIVE/0.1",
            "observations": [{"id": "r", "raw": {"x": [1]}},
                             {"id": "r", "raw": {"x": [2]}}],
        }
        with self.assertRaises(NovaError):
            extract_numeric_path(duplicate, "r", ["raw", "x"], [1])
        with self.assertRaises(NovaError):
            validate_descriptor({
                "format": "nova.tensor-descriptor/0.1", "dtype": "f64",
                "shape": [1], "data": [1],
            }, max_cells=0)


if __name__ == "__main__":
    unittest.main()
