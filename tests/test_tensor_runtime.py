import copy
import math
from pathlib import Path
import unittest

from nova.core import OPS
from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.obs import read_archive
from nova.tensor import (
    MAX_TENSOR_CELLS,
    STREAM_OPS,
    TENSOR_OPS,
    descriptor_from_array,
    evaluate,
    extract_numeric_path,
    flatten,
    index,
    reshape,
    shape,
    validate_descriptor,
    window_descriptor,
    window_mean,
    window_sum,
)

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
        with self.assertRaises(NovaError):
            extract_numeric_path(archive, "r1", ["raw", "matrix"], (2, 2))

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

    def test_rejects_non_array_source_path_and_reports_invalid_data_as_validation(self):
        with self.assertRaises(NovaError) as caught:
            validate_descriptor({
                "format": "nova.tensor-descriptor/0.1", "dtype": "f64",
                "shape": [1], "data": [1],
                "source": {
                    "archiveFormat": "NOVA-OBS-ARCHIVE/0.1",
                    "recordId": "r",
                    "path": ("raw", "x"),
                },
            })
        self.assertEqual(caught.exception.code, ErrorCode.INVALID_INPUT)
        self.assertEqual(caught.exception.category, ErrorCategory.VALIDATION)

        with self.assertRaises(NovaError) as caught:
            validate_descriptor({
                "format": "nova.tensor-descriptor/0.1", "dtype": "f64",
                "shape": [1], "data": "1",
            })
        self.assertEqual(caught.exception.code, ErrorCode.INVALID_INPUT)
        self.assertEqual(caught.exception.category, ErrorCategory.VALIDATION)


class TensorStreamOperationTests(unittest.TestCase):
    def setUp(self):
        self.archive = read_archive(FIXTURE.read_bytes())
        self.record = self.archive["observations"][1]
        self.stream = extract_numeric_path(
            self.archive, self.record["id"], ["raw", "samples"], [3],
            label="samples", unit="relative",
        )

    def test_registered_core_ops_match_the_reserved_surface(self):
        self.assertEqual(
            set(TENSOR_OPS),
            {
                "core.tensor.f64.reshape",
                "core.tensor.f64.shape",
                "core.tensor.f64.flatten",
                "core.tensor.f64.index",
            },
        )
        self.assertEqual(
            set(STREAM_OPS),
            {"core.stream.f64.window.mean", "core.stream.f64.window.sum"},
        )
        for name, inputs in {**TENSOR_OPS, **STREAM_OPS}.items():
            self.assertEqual(OPS[name][0], inputs, name)
        self.assertEqual({name for name in OPS if name.startswith(("core.tensor.", "core.stream."))},
                         set(TENSOR_OPS) | set(STREAM_OPS))

    def test_reshape_preserves_data_semantics_and_provenance(self):
        before = copy.deepcopy(self.stream)
        result = reshape(self.stream, [3, 1])
        self.assertEqual(result["shape"], [3, 1])
        self.assertEqual(result["data"], before["data"])
        self.assertEqual(result["order"], "row-major")
        self.assertEqual(result["semantics"], before["semantics"])
        self.assertEqual(result["source"], before["source"])
        self.assertEqual(validate_descriptor(result), result)
        self.assertEqual(self.stream, before)

        evaluated = evaluate("core.tensor.f64.reshape", [self.stream, [3, 1]])
        self.assertEqual(evaluated, result)
        self.assertEqual(shape(evaluated), [3, 1])
        self.assertEqual(flatten(evaluated), before["data"])
        self.assertEqual(index(evaluated, [1, 0]), -3.0)

    def test_reshape_accepts_plain_rank1_array_without_provenance(self):
        result = reshape([1, 2, 3, 4], [2, 2])
        self.assertEqual(result["shape"], [2, 2])
        self.assertEqual(result["data"], [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(result["order"], "row-major")
        self.assertNotIn("source", result)
        self.assertNotIn("semantics", result)
        self.assertEqual(flatten(result), [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(index(result, [1, 1]), 4.0)

    def test_reshape_rejects_bad_shapes_and_nonfinite_elements(self):
        bad_shapes = [
            [2, 2], [0], [-1], [2.0], [True], "3", (1, 3),
            [1, 1, 1, 1, 1], [1_000_000, 1_000_000],
        ]
        for bad in bad_shapes:
            with self.subTest(shape=bad), self.assertRaises(NovaError):
                reshape(self.stream, bad)
        with self.assertRaises(NovaError):
            reshape([1.0, math.nan], [2])
        with self.assertRaises(NovaError):
            reshape(reshape([1, 2, 3, 4], [2, 2]), [4])
        with self.assertRaises(NovaError):
            reshape(self.stream, [3], max_cells=2)

    def test_shape_flatten_and_index_fail_closed(self):
        matrix = reshape([1, 2, 3, 4], [2, 2])
        self.assertEqual(shape(matrix), [2, 2])
        with self.assertRaises(NovaError):
            shape([1, 2, 3, 4])
        bad_desc = copy.deepcopy(matrix)
        bad_desc["shape"] = [3, 2]
        with self.assertRaises(NovaError):
            flatten(bad_desc)
        for indices in ([0], [0, 0, 0], [2, 0], [0, 2], [-1, 0], [True, 0], [0.0, 0]):
            with self.subTest(indices=indices), self.assertRaises(NovaError):
                index(matrix, indices)
        with self.assertRaises(NovaError):
            index([1, 2, 3, 4], [0])

    def test_index_accepts_varargs_or_explicit_indices_and_rejects_mixed_forms(self):
        matrix = reshape([1, 2, 3, 4], [2, 2])
        self.assertEqual(index(matrix, 1, 0), 3.0)
        self.assertEqual(index(matrix, indices=[1, 1]), 4.0)
        self.assertEqual(evaluate("core.tensor.f64.index", [matrix, 1, 0]), 3.0)
        self.assertEqual(evaluate("core.tensor.f64.index", [matrix, [1, 1]]), 4.0)
        self.assertEqual(index(reshape([7], [1]), 0), 7.0)
        for args in ([matrix, [1], 0], [matrix, 1, [0]], [matrix, [1, 0], 0]):
            with self.subTest(args=args), self.assertRaises(NovaError):
                evaluate("core.tensor.f64.index", args)
        with self.assertRaises(NovaError):
            index(matrix)

    def test_window_sum_and_mean_match_fsum_oracle(self):
        cases = [
            ([1.0, 2.0, 3.0, 4.0], 2, 1, [3.0, 5.0, 7.0], [1.5, 2.5, 3.5]),
            ([1.0, 2.0, 3.0, 4.0, 5.0], 3, 2, [6.0, 12.0], [2.0, 4.0]),
            ([0.1, 0.2], 2, 1, [math.fsum([0.1, 0.2])], [math.fsum([0.1, 0.2]) / 2.0]),
            ([-0.0, 0.0], 2, 1, [0.0], [0.0]),
        ]
        for series, window, step, expected_sum, expected_mean in cases:
            with self.subTest(series=series, window=window, step=step):
                self.assertEqual(window_sum(series, window, step), expected_sum)
                self.assertEqual(window_mean(series, window, step), expected_mean)
                self.assertEqual(
                    evaluate("core.stream.f64.window.sum", [series, window, step]),
                    expected_sum,
                )
                self.assertEqual(
                    evaluate("core.stream.f64.window.mean", [series, window, step]),
                    expected_mean,
                )
        self.assertEqual(window_mean(self.stream, 2, 1), [-1.44, -1.49999995])
        self.assertEqual(
            window_sum(descriptor_from_array([1.0, 2.0, 3.0], shape=[3]), 2, 1),
            [3.0, 5.0],
        )

    def test_window_rejects_bad_parameters_domains_and_limits(self):
        bad = [
            ([], 1, 1),
            ([1.0], 0, 1),
            ([1.0], -1, 1),
            ([1.0], 1, 0),
            ([1.0], 1, -2),
            ([1.0, 2.0], 3, 1),
            ([1.0], 1.0, 1),
            ([1.0], 1, True),
            ([1.0], 1 << 31, 1),
            ([1.0, math.nan], 1, 1),
            ([1.0, math.inf], 1, 1),
            ([1.0, "2"], 1, 1),
            ([1.0, True], 1, 1),
            ("123", 1, 1),
            (reshape([1, 2, 3, 4], [2, 2]), 2, 1),
        ]
        for series, window, step in bad:
            with self.subTest(series=series, window=window, step=step):
                with self.assertRaises(NovaError):
                    window_sum(series, window, step)
                with self.assertRaises(NovaError):
                    window_mean(series, window, step)
        with self.assertRaises(NovaError) as caught:
            window_sum([1.0] * 5, 1, 1, max_cells=3)
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)
        self.assertEqual(caught.exception.category, ErrorCategory.VALIDATION)
        with self.assertRaises(NovaError):
            window_mean([1.0] * (MAX_TENSOR_CELLS + 1), 1, 1)
        with self.assertRaises(NovaError):
            window_sum([1e308, 1e308], 2, 1)

    def test_window_descriptor_keeps_provenance_and_rejects_bad_reducers(self):
        result = window_descriptor(self.stream, 2, 1, reducer="mean")
        self.assertEqual(result["shape"], [2])
        self.assertEqual(result["data"], [-1.44, -1.49999995])
        self.assertEqual(result["semantics"], self.stream["semantics"])
        self.assertEqual(result["source"], self.stream["source"])
        self.assertEqual(result["order"], "row-major")
        self.assertEqual(validate_descriptor(result), result)
        summed = window_descriptor(self.stream, 2, 1, reducer="sum")
        self.assertEqual(summed["data"], [-2.88, -2.9999999])
        self.assertEqual(summed["source"], self.stream["source"])
        for reducer in ("min", "max", "median", None, 1):
            with self.subTest(reducer=reducer), self.assertRaises(NovaError):
                window_descriptor(self.stream, 2, 1, reducer=reducer)
        with self.assertRaises(NovaError):
            window_descriptor(reshape([1, 2, 3, 4], [2, 2]), 2, 1, reducer="sum")

    def test_descriptor_from_array_validates_source_and_semantics(self):
        source = self.stream["source"]
        result = descriptor_from_array([1.0, 2.0], source=source, label="derived", unit="relative")
        self.assertEqual(result["shape"], [2])
        self.assertEqual(result["semantics"], {"kind": "stream", "label": "derived", "unit": "relative"})
        self.assertEqual(result["source"], source)
        with self.assertRaises(NovaError):
            descriptor_from_array([1.0], source={**source, "authentic": True})
        with self.assertRaises(NovaError):
            descriptor_from_array([1.0], source={**source, "path": ["hypothesis", "note"]})
        with self.assertRaises(NovaError):
            descriptor_from_array([1.0], kind="unknown")
        with self.assertRaises(NovaError):
            descriptor_from_array([1.0, 2.0], shape=(2,))

    def test_evaluate_is_fail_closed_on_unknown_ops_versions_and_arity(self):
        bad_ops = [
            "core.tensor.f64.reshape.v2",
            "core.tensor.f64.broadcast",
            "core.stream.f64.window.min",
            "core.stream.f64.window.mean.v2",
            "core.stream.f64.window.mean@0.1",
            "",
            None,
            42,
        ]
        for op in bad_ops:
            with self.subTest(op=op), self.assertRaises(NovaError) as caught:
                evaluate(op, [self.stream, [3]])
            self.assertEqual(caught.exception.code, ErrorCode.UNSUPPORTED_OPERATION)
            self.assertEqual(caught.exception.category, ErrorCategory.UNSUPPORTED)
        for op, args in [
            ("core.tensor.f64.reshape", [self.stream]),
            ("core.tensor.f64.reshape", [self.stream, [3], [3]]),
            ("core.tensor.f64.shape", []),
            ("core.tensor.f64.flatten", [[1.0], [2.0]]),
            ("core.tensor.f64.index", [self.stream]),
            ("core.stream.f64.window.mean", [self.stream, 2]),
            ("core.stream.f64.window.sum", [self.stream, 2, 1, 1]),
        ]:
            with self.subTest(op=op, args=args), self.assertRaises(NovaError):
                evaluate(op, args)

    def test_operations_are_deterministic_and_do_not_mutate_inputs(self):
        data = [0.1, 0.2, 0.3, 0.4, 0.5]
        source_desc = descriptor_from_array(data, source=self.stream["source"])
        before = copy.deepcopy(source_desc)
        first = window_descriptor(source_desc, 2, 2, reducer="sum")
        second = window_descriptor(source_desc, 2, 2, reducer="sum")
        self.assertEqual(first, second)
        self.assertEqual(source_desc, before)
        reshaped = reshape(source_desc, [5, 1])
        self.assertEqual(reshaped["source"], before["source"])
        self.assertEqual(flatten(reshaped), data)
        self.assertEqual(source_desc, before)

    def test_descriptor_from_array_defaults_rank_aware_semantics(self):
        vector = descriptor_from_array([1.0, 2.0], label="samples")
        self.assertEqual(vector["semantics"], {"kind": "stream", "label": "samples"})
        matrix = descriptor_from_array([1.0, 2.0, 3.0, 4.0], shape=[2, 2], label="grid")
        self.assertEqual(matrix["semantics"], {"kind": "tensor", "label": "grid"})
        self.assertEqual(matrix["shape"], [2, 2])
        self.assertEqual(validate_descriptor(matrix), matrix)
        cube = descriptor_from_array([1.0] * 8, shape=[2, 2, 2])
        self.assertEqual(cube["semantics"], {"kind": "tensor"})
        with self.assertRaises(NovaError):
            descriptor_from_array([1.0], kind="unknown")

    def test_rank3_and_rank4_extraction_and_indexing_preserve_provenance(self):
        archive = {
            "format": "NOVA-OBS-ARCHIVE/0.1",
            "observations": [{
                "id": "cube-1",
                "raw": {"cube": [[[1, 2], [3, 4]], [[5, 6], [7, 8]]]},
            }],
        }
        cube = extract_numeric_path(archive, "cube-1", ["raw", "cube"], [2, 2, 2], unit="relative")
        self.assertEqual(cube["shape"], [2, 2, 2])
        self.assertEqual(cube["data"], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0])
        self.assertEqual(cube["semantics"], {"kind": "tensor", "unit": "relative"})
        self.assertEqual(cube["source"]["path"], ["raw", "cube"])
        self.assertEqual(index(cube, [1, 0, 1]), 6.0)
        self.assertEqual(evaluate("core.tensor.f64.index", [cube, 1, 0, 1]), 6.0)
        self.assertEqual(flatten(cube), cube["data"])
        carrier = descriptor_from_array(
            cube["data"], shape=[8], source=cube["source"], kind="tensor", unit="relative"
        )
        rank4 = reshape(carrier, [2, 2, 2, 1])
        self.assertEqual(rank4["shape"], [2, 2, 2, 1])
        self.assertEqual(rank4["source"], cube["source"])
        self.assertEqual(rank4["semantics"], cube["semantics"])
        self.assertEqual(index(rank4, [1, 0, 1, 0]), 6.0)
        for bad in ([0, 0, 0, 1], [2, 0, 0, 0], [1, 0, 1], [1, 0, 1, 0, 0]):
            with self.subTest(indices=bad), self.assertRaises(NovaError):
                index(rank4, bad)

    def test_ranked_indexing_and_stream_windows_exhaustive_small_domains(self):
        # Exhaust small row-major shapes against an independent coordinate-to-offset oracle.
        for rows in range(1, 4):
            for columns in range(1, 4):
                values = [float(i + 1) for i in range(rows * columns)]
                descriptor = reshape(values, [rows, columns])
                self.assertEqual(flatten(descriptor), values)
                for row in range(rows):
                    for column in range(columns):
                        self.assertEqual(index(descriptor, [row, column]),
                                         values[row * columns + column])

        # Every valid (window, step) pair agrees with a direct slicing + fsum oracle.
        series = [0.1, -0.2, 1e16, 1.0, -1e16, 3.5, -0.0]
        for window in range(1, len(series) + 1):
            for step in range(1, len(series) + 2):
                expected = [
                    math.fsum(series[start:start + window])
                    for start in range(0, len(series) - window + 1, step)
                ]
                self.assertEqual(window_sum(series, window, step), expected)
                self.assertEqual(window_mean(series, window, step),
                                 [total / float(window) for total in expected])

    def test_limit_and_overflow_errors_use_structured_taxonomy(self):
        with self.assertRaises(NovaError) as caught:
            reshape([1.0, 2.0, 3.0], [1_000_000, 1_000_000])
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)
        self.assertEqual(caught.exception.category, ErrorCategory.VALIDATION)
        with self.assertRaises(NovaError) as caught:
            window_sum([1e308, 1e308], 2, 1)
        self.assertEqual(caught.exception.code, ErrorCode.OVERFLOW)
        self.assertEqual(caught.exception.category, ErrorCategory.EXECUTION)
        with self.assertRaises(NovaError) as caught:
            evaluate("core.stream.f64.window.mean", [[1.0] * 5, 1, 1], max_cells=3)
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)


if __name__ == "__main__":
    unittest.main()
