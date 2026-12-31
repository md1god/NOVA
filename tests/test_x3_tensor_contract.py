import json
import math
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "docs" / "schemas" / "nova-tensor-descriptor-0.1.schema.json"
SPEC = ROOT / "docs" / "spec" / "typed-stream-tensor-contract.md"
OBS_FIXTURE = ROOT / "tests" / "fixtures" / "explorer-archive.json"


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _is_finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _shape_product(shape):
    product = 1
    for dim in shape:
        product *= dim
    return product


def _validate_descriptor(desc):
    # Contract-level checks that JSON Schema cannot fully express.
    if desc.get("format") != "nova.tensor-descriptor/0.1":
        raise ValueError("format must be nova.tensor-descriptor/0.1")
    if desc.get("dtype") != "f64":
        raise ValueError("dtype must be f64")
    shape = desc.get("shape")
    if not isinstance(shape, list) or not (1 <= len(shape) <= 4):
        raise ValueError("shape rank must be 1..4")
    for dim in shape:
        if not isinstance(dim, int) or isinstance(dim, bool) or not (1 <= dim <= 1_000_000):
            raise ValueError("shape dims must be positive integers within limit")
    data = desc.get("data")
    if not isinstance(data, list) or len(data) > 1_000_000:
        raise ValueError("data must be a bounded list")
    for value in data:
        if not _is_finite_number(value):
            raise ValueError("data elements must be finite numbers")
    if _shape_product(shape) != len(data):
        raise ValueError("shape product must equal len(data)")
    if "order" in desc and desc["order"] != "row-major":
        raise ValueError("order must be row-major when present")
    semantics = desc.get("semantics")
    if semantics is not None:
        if semantics.get("kind") not in {"tensor", "stream"}:
            raise ValueError("semantics.kind must be tensor or stream")
    source = desc.get("source")
    if source is not None:
        if source.get("archiveFormat") != "NOVA-OBS-ARCHIVE/0.1":
            raise ValueError("source.archiveFormat must be NOVA-OBS-ARCHIVE/0.1")
        path = source.get("path")
        if not isinstance(path, list) or not path:
            raise ValueError("source.path must be non-empty")
        for token in path:
            if isinstance(token, int) and not isinstance(token, bool):
                if token < 0:
                    raise ValueError("path index must be non-negative")
            elif isinstance(token, str):
                if not token:
                    raise ValueError("path key must be non-empty")
            else:
                raise ValueError("path token must be string or int")
    return desc


class X3TensorContractSchemaTests(unittest.TestCase):
    def test_schema_is_well_formed_and_declares_fail_closed_shape(self):
        schema = _load_json(SCHEMA)
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["properties"]["format"]["const"], "nova.tensor-descriptor/0.1")
        self.assertEqual(schema["properties"]["dtype"]["enum"], ["f64"])
        self.assertEqual(schema["properties"]["shape"]["minItems"], 1)
        self.assertEqual(schema["properties"]["shape"]["maxItems"], 4)
        self.assertEqual(schema["properties"]["data"]["maxItems"], 1_000_000)
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(
            schema["properties"]["source"]["properties"]["archiveFormat"]["const"],
            "NOVA-OBS-ARCHIVE/0.1",
        )

    def test_valid_rank1_stream_descriptor_matches_contract(self):
        desc = _validate_descriptor(
            {
                "format": "nova.tensor-descriptor/0.1",
                "dtype": "f64",
                "shape": [3],
                "data": [0.12, -3, 1e-7],
                "order": "row-major",
                "semantics": {"kind": "stream", "label": "samples"},
                "source": {
                    "archiveFormat": "NOVA-OBS-ARCHIVE/0.1",
                    "recordId": "nova-observation-9b4a4cb1-f0f7-4a02-91fe-035c687d56a2",
                    "path": ["raw", "samples"],
                },
            }
        )
        self.assertEqual(_shape_product(desc["shape"]), len(desc["data"]))

    def test_valid_rank2_matrix_descriptor_matches_contract(self):
        desc = _validate_descriptor(
            {
                "format": "nova.tensor-descriptor/0.1",
                "dtype": "f64",
                "shape": [2, 3],
                "data": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
                "semantics": {"kind": "tensor"},
            }
        )
        self.assertEqual(desc["shape"], [2, 3])

    def test_invalid_descriptors_fail_closed(self):
        bad = [
            {  # shape/product mismatch
                "format": "nova.tensor-descriptor/0.1",
                "dtype": "f64",
                "shape": [2, 2],
                "data": [1.0, 2.0, 3.0],
            },
            {  # non-finite
                "format": "nova.tensor-descriptor/0.1",
                "dtype": "f64",
                "shape": [2],
                "data": [1.0, math.inf],
            },
            {  # NaN
                "format": "nova.tensor-descriptor/0.1",
                "dtype": "f64",
                "shape": [1],
                "data": [math.nan],
            },
            {  # bool is not a number
                "format": "nova.tensor-descriptor/0.1",
                "dtype": "f64",
                "shape": [1],
                "data": [True],
            },
            {  # rank too high
                "format": "nova.tensor-descriptor/0.1",
                "dtype": "f64",
                "shape": [1, 1, 1, 1, 1],
                "data": [1.0],
            },
            {  # zero dim
                "format": "nova.tensor-descriptor/0.1",
                "dtype": "f64",
                "shape": [0],
                "data": [],
            },
            {  # unknown format
                "format": "nova.tensor-descriptor/0.2",
                "dtype": "f64",
                "shape": [1],
                "data": [1.0],
            },
        ]
        for desc in bad:
            with self.assertRaises(ValueError):
                _validate_descriptor(desc)

    def test_obs_fixture_numeric_path_is_contract_compatible(self):
        # Contract-only extraction check: the existing Explorer OBS fixture contains a
        # numeric vector at raw.samples that matches rank-1 f64 stream expectations.
        archive = _load_json(OBS_FIXTURE)
        record = archive["observations"][1]
        samples = record["raw"]["samples"]
        desc = _validate_descriptor(
            {
                "format": "nova.tensor-descriptor/0.1",
                "dtype": "f64",
                "shape": [len(samples)],
                "data": samples,
                "semantics": {"kind": "stream", "label": "samples"},
                "source": {
                    "archiveFormat": archive["format"],
                    "recordId": record["id"],
                    "path": ["raw", "samples"],
                },
            }
        )
        self.assertEqual(desc["data"], [0.12, -3, 1e-7])

    def test_spec_contains_required_contract_sections(self):
        text = SPEC.read_text(encoding="utf-8")
        required = [
            "Typed stream/tensor operation contract",
            "No implementation is implied",
            "No numeric payload carries universal semantic meaning",
            "core.tensor.f64.reshape",
            "core.tensor.f64.flatten",
            "core.stream.f64.window.mean",
            "core.stream.f64.window.sum",
            "fail closed",
            "ADR-0016",
            "ADR-0024",
            "NOVA-OBS-ARCHIVE/0.1",
            "max_tensor_cells",
        ]
        for needle in required:
            self.assertIn(needle, text)

    def test_reserved_operation_names_match_runtime_library_surface(self):
        from nova.core import OPS
        from nova.errors import ErrorCode, NovaError
        from nova.tensor import MAX_RANK, MAX_TENSOR_CELLS, STREAM_OPS, TENSOR_OPS, evaluate

        spec_text = SPEC.read_text(encoding="utf-8")
        for name in (
            "core.tensor.f64.reshape",
            "core.tensor.f64.shape",
            "core.tensor.f64.flatten",
            "core.tensor.f64.index",
        ):
            self.assertIn(name, spec_text)
            self.assertIn(name, TENSOR_OPS)
            self.assertEqual(OPS[name][0], TENSOR_OPS[name])
        for name in ("core.stream.f64.window.mean", "core.stream.f64.window.sum"):
            self.assertIn(name, spec_text)
            self.assertIn(name, STREAM_OPS)
            self.assertEqual(OPS[name][0], STREAM_OPS[name])
        self.assertEqual(MAX_TENSOR_CELLS, 1_000_000)
        self.assertEqual(MAX_RANK, 4)
        with self.assertRaises(NovaError) as caught:
            evaluate("core.stream.f64.window.min", ([1.0], 1, 1))
        self.assertEqual(caught.exception.code, ErrorCode.UNSUPPORTED_OPERATION)


if __name__ == "__main__":
    unittest.main()
