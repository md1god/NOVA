import math
import struct
import unittest
from typing import get_type_hints
from unittest.mock import patch

from nova import wasm_memory as wasm_memory_module
from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.wasm_memory import (
    MAX_LINEAR_MEMORY_BYTES,
    WASM_PAGE_BYTES,
    LinearMemoryPlan,
    MAX_BUFFER_NAME_BYTES,
    MemorySpan,
    NamedMemorySpan,
    pack_f64_array,
    plan_linear_memory,
    unpack_f64_array,
    validate_f64_span,
    validate_memory_size,
)


class WasmMemoryPreflightTests(unittest.TestCase):
    def test_little_endian_round_trip_preserves_binary64_bits(self):
        values = [0.0, -0.0, 1.0, -2.5, 5e-324, 1.7976931348623157e308]
        payload = pack_f64_array(values)
        self.assertEqual(payload[:8], struct.pack("<d", 0.0))
        self.assertEqual(unpack_f64_array(payload), tuple(values))
        self.assertEqual(struct.pack("<d", unpack_f64_array(payload)[1]), struct.pack("<d", -0.0))

    def test_rejects_nonfinite_and_non_numeric_host_values_without_repr(self):
        class HostValue:
            def __repr__(self):
                raise AssertionError("host repr must not run")

        for value in (True, "1", None, HostValue(), math.nan, math.inf, -math.inf, 10**1000):
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaises(NovaError):
                    pack_f64_array([value])

    def test_rejects_host_list_subclasses_with_custom_iteration(self):
        class HostList(list):
            def __iter__(self):
                raise AssertionError("host iteration must not run")

        with self.assertRaises(NovaError):
            pack_f64_array(HostList([1.0]))

    def test_rejects_invalid_span_alignment_bounds_and_lengths(self):
        memory = WASM_PAGE_BYTES
        for pointer, length in ((0, 0), (8, 0), (8, 1), (1, 1), (8, -1), (8, True), (memory, 1), (0xFFFFFFF8, 2), (16, 1_000_001)):
            with self.subTest(pointer=pointer, length=length), self.assertRaises(NovaError):
                validate_f64_span(pointer, length, memory)

    def test_accepts_empty_aligned_span_at_memory_end(self):
        span = validate_f64_span(WASM_PAGE_BYTES, 0, WASM_PAGE_BYTES)
        self.assertEqual((span.pointer, span.length, span.byte_length, span.end),
                         (WASM_PAGE_BYTES, 0, 0, WASM_PAGE_BYTES))

    def test_memory_size_requires_page_alignment_and_stays_bounded(self):
        self.assertEqual(validate_memory_size(WASM_PAGE_BYTES), WASM_PAGE_BYTES)
        with self.assertRaises(NovaError):
            validate_memory_size(WASM_PAGE_BYTES + 1)
        with self.assertRaises(NovaError):
            validate_memory_size(MAX_LINEAR_MEMORY_BYTES + WASM_PAGE_BYTES)

    def test_f64_pack_rejects_integers_outside_exact_binary64_input_range(self):
        limit = 1 << 53
        self.assertEqual(unpack_f64_array(pack_f64_array([-limit, limit])), (-float(limit), float(limit)))
        for value in (limit + 1, -limit - 1):
            with self.subTest(value=value), self.assertRaises(NovaError):
                pack_f64_array([value])

    def test_direct_memory_span_construction_cannot_bypass_pointer_and_length_checks(self):
        for pointer, length in (
            (0, 0), (8, 0), (1, 1), (16, True), (16, -1), (16, 1.0),
            (0xFFFFFFF8, 2),
        ):
            with self.subTest(pointer=pointer, length=length), self.assertRaises(NovaError):
                MemorySpan(pointer, length)

    def test_direct_plan_rejects_host_subclasses_with_overridden_span_properties(self):
        class HostSpan(MemorySpan):
            @property
            def end(self):
                raise AssertionError("host span override must not be invoked")

        class HostNamedSpan(NamedMemorySpan):
            pass

        with self.assertRaises(NovaError):
            NamedMemorySpan("input", HostSpan(16, 1))
        with self.assertRaises(NovaError):
            LinearMemoryPlan(WASM_PAGE_BYTES, (HostNamedSpan("input", MemorySpan(16, 1)),), ())

    def test_named_spans_and_direct_plans_validate_names_bounds_and_overlap(self):
        safe = MemorySpan(16, 2)
        with self.assertRaises(NovaError):
            NamedMemorySpan("", safe)
        with self.assertRaises(NovaError):
            NamedMemorySpan("bad", object())
        with self.assertRaises(NovaError):
            NamedMemorySpan("bad\ud800", safe)

        left = NamedMemorySpan("input", MemorySpan(16, 2))
        right = NamedMemorySpan("output", MemorySpan(24, 1))
        with self.assertRaises(NovaError):
            LinearMemoryPlan(WASM_PAGE_BYTES, (left,), (right,))
        outside = NamedMemorySpan("outside", MemorySpan(WASM_PAGE_BYTES, 1))
        with self.assertRaises(NovaError):
            LinearMemoryPlan(WASM_PAGE_BYTES, (outside,), ())

    def test_named_span_caps_utf8_name_bytes_and_plan_rejects_duplicate_names(self):
        span = MemorySpan(16, 1)
        with self.assertRaises(NovaError):
            NamedMemorySpan("x" * (MAX_BUFFER_NAME_BYTES + 1), span)
        repeated = NamedMemorySpan("same", MemorySpan(16, 1))
        repeated_again = NamedMemorySpan("same", MemorySpan(24, 1))
        with self.assertRaises(NovaError):
            LinearMemoryPlan(WASM_PAGE_BYTES, (repeated, repeated_again), ())

    def test_memory_plan_caps_zero_length_buffer_fanout_and_exports_runtime_types(self):
        with patch.object(wasm_memory_module, "MAX_MEMORY_BUFFER_COUNT", 2):
            with self.assertRaises(NovaError):
                plan_linear_memory({"a": 0, "b": 0}, {"c": 0})
        hints = get_type_hints(wasm_memory_module.plan_linear_memory)
        self.assertIn("input_lengths", hints)
        self.assertIn("output_capacities", hints)

    def test_memory_plan_is_aligned_nonoverlapping_and_deterministic(self):
        first = plan_linear_memory(
            {"z": 3, "a": 2}, {"result": 5, "scratch": 1}
        )
        second = plan_linear_memory(
            {"a": 2, "z": 3}, {"scratch": 1, "result": 5}
        )
        self.assertEqual(first, second)
        spans = [item.span for item in first.inputs + first.outputs]
        self.assertTrue(all(span.pointer % 8 == 0 for span in spans))
        self.assertEqual(first.inputs[0].name, "a")
        self.assertEqual(first.outputs[0].name, "result")
        for left, right in zip(spans, spans[1:]):
            self.assertLessEqual(left.end, right.pointer)
        self.assertGreaterEqual(first.memory_bytes, max(span.end for span in spans))

    def test_unpack_accepts_typed_memoryview_without_changing_byte_count(self):
        raw = pack_f64_array([1.25, -3.5])
        byte_view = memoryview(raw)
        self.assertEqual(unpack_f64_array(byte_view), (1.25, -3.5))
        with self.assertRaises(NovaError):
            unpack_f64_array(memoryview(raw).cast("d"))

    def test_memory_plan_rejects_non_string_buffer_names(self):
        with self.assertRaises(NovaError):
            plan_linear_memory({1: 2}, {})
        with self.assertRaises(NovaError):
            plan_linear_memory({}, {"": 2})

    def test_memory_plan_rejects_host_mapping_and_string_subclasses_without_hooks(self):
        class HostMapping(dict):
            def keys(self):
                raise AssertionError("host mapping keys hook must not run")

        class HostName(str):
            def __lt__(self, other):
                raise AssertionError("host string ordering hook must not run")

        with self.assertRaises(NovaError):
            plan_linear_memory(HostMapping({"x": 1}), {})
        with self.assertRaises(NovaError):
            plan_linear_memory({HostName("x"): 1}, {})

    def test_memory_plan_fails_before_exceeding_configured_budget(self):
        with self.assertRaises(NovaError) as caught:
            plan_linear_memory({"matrix": 1_000_000}, {"output": 1_000_000}, max_memory_bytes=WASM_PAGE_BYTES)
        self.assertEqual(caught.exception.code, ErrorCode.LIMIT_EXCEEDED)
        self.assertEqual(caught.exception.category, ErrorCategory.RESOURCE)

    def test_array_packing_and_memory_plan_respect_lowered_limits(self):
        with self.assertRaises(NovaError):
            pack_f64_array([1.0, 2.0], max_array_length=1)
        with self.assertRaises(NovaError):
            unpack_f64_array(pack_f64_array([1.0, 2.0]), max_array_length=1)
        with self.assertRaises(NovaError):
            plan_linear_memory({"x": 2}, {}, max_array_length=1)


if __name__ == "__main__":
    unittest.main()
