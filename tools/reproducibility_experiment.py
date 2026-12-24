#!/usr/bin/env python3
"""Deterministic 20-case NOVA-vs-Python reproducibility experiment.

This deliberately does NOT call an LLM. It measures the executable/verification
layer using fixed, independently specified Python answers. Model-generation quality
and token cost require a separately controlled model run.
"""
from __future__ import annotations

import argparse
import copy
import json
import platform
import statistics
import sys
import time
from pathlib import Path

from nova.core import execute_module
from nova.pybackend import execute_module_compiled
from nova.receipt import digest, make_receipt, verify_receipt

CASES = [
    ("add_positive", "core.i32.add.checked", 19, 23, lambda x, y: x + y),
    ("add_negative", "core.i32.add.checked", -91, 37, lambda x, y: x + y),
    ("sub_positive", "core.i32.sub.checked", 91, 37, lambda x, y: x - y),
    ("sub_negative", "core.i32.sub.checked", -19, 23, lambda x, y: x - y),
    ("mul_small", "core.i32.mul.checked", 17, 19, lambda x, y: x * y),
    ("mul_negative", "core.i32.mul.checked", -13, 11, lambda x, y: x * y),
    ("div_exact", "core.i32.div.checked", 144, 12, lambda x, y: int(x / y)),
    ("div_negative", "core.i32.div.checked", -143, 11, lambda x, y: int(x / y)),
    ("rem_positive", "core.i32.rem.checked", 143, 11, lambda x, y: x - int(x / y) * y),
    ("rem_negative", "core.i32.rem.checked", -143, 11, lambda x, y: x - int(x / y) * y),
    ("equal_true", "core.i32.eq", 42, 42, lambda x, y: x == y),
    ("equal_false", "core.i32.eq", 42, 41, lambda x, y: x == y),
    ("not_equal", "core.i32.ne", 42, 41, lambda x, y: x != y),
    ("less_true", "core.i32.lt", -5, 2, lambda x, y: x < y),
    ("less_equal_true", "core.i32.le", 7, 7, lambda x, y: x <= y),
    ("greater_true", "core.i32.gt", 9, -2, lambda x, y: x > y),
    ("greater_equal_true", "core.i32.ge", 9, 9, lambda x, y: x >= y),
    ("add_zero", "core.i32.add.checked", 0, 0, lambda x, y: x + y),
    ("mul_zero", "core.i32.mul.checked", -999, 0, lambda x, y: x * y),
    ("rem_zero_result", "core.i32.rem.checked", 121, 11, lambda x, y: x - int(x / y) * y),
]


def module_for(op: str) -> dict:
    result_type = "bool" if op in {
        "core.i32.eq", "core.i32.ne", "core.i32.lt",
        "core.i32.le", "core.i32.gt", "core.i32.ge",
    } else "i32"
    return {
        "format": "nova.graph/0.1",
        "module": "reproducibility_experiment",
        "graphs": [{
            "name": "main",
            "nodes": [
                {"id": "x", "op": "core.input", "version": 1,
                 "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
                {"id": "y", "op": "core.input", "version": 1,
                 "inputs": {}, "outputs": {"value": "i32"}, "attributes": {}},
                {"id": "answer", "op": op, "version": 1,
                 "inputs": {"left": "x.value", "right": "y.value"},
                 "outputs": {"value": result_type}, "attributes": {}},
            ],
            "outputs": {"answer": "answer.value"},
        }],
    }


def timed(fn, repeats: int) -> tuple[object, float]:
    start = time.perf_counter()
    value = None
    for _ in range(repeats):
        value = fn()
    return value, (time.perf_counter() - start) / repeats


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default="experiment-report.json")
    parser.add_argument("--repeats", type=int, default=100)
    args = parser.parse_args()
    if args.repeats < 1 or args.repeats > 10000:
        parser.error("--repeats must be between 1 and 10000")

    rows = []
    python_times, interpreter_times, backend_times, verify_times = [], [], [], []
    correct = receipt_ok = tamper_detected = 0

    for name, op, x, y, oracle in CASES:
        expected = {"answer": oracle(x, y)}
        module = module_for(op)
        inputs = {"x": x, "y": y}

        py_value, py_seconds = timed(lambda: {"answer": oracle(x, y)}, args.repeats)
        ref_value, ref_seconds = timed(
            lambda: execute_module(copy.deepcopy(module), "main", {}, inputs), args.repeats
        )
        backend_value, backend_seconds = timed(
            lambda: execute_module_compiled(copy.deepcopy(module), "main", {}, inputs), args.repeats
        )
        python_times.append(py_seconds)
        interpreter_times.append(ref_seconds)
        backend_times.append(backend_seconds)

        answers_match = py_value == expected and ref_value == expected and backend_value == expected
        correct += int(answers_match)

        receipt = make_receipt(module, graph="main", inputs=inputs)
        verified, verify_seconds = timed(lambda: verify_receipt(receipt), 1)
        verify_times.append(verify_seconds)
        is_reproducible = verified == [] and receipt["result"] == expected
        receipt_ok += int(is_reproducible)

        tampered = copy.deepcopy(receipt)
        original = tampered["result"]["answer"]
        tampered["result"]["answer"] = (not original) if type(original) is bool else original + 1
        # Recompute the public digest intentionally: this tests semantic replay,
        # not merely whether a stale checksum catches a changed JSON value.
        tampered["digests"]["result"] = digest(tampered["result"])
        rejected = bool(verify_receipt(tampered))
        tamper_detected += int(rejected)

        rows.append({
            "case": name, "operation": op, "inputs": inputs,
            "python_oracle": expected["answer"],
            "interpreter": ref_value["answer"],
            "python_backend": backend_value["answer"],
            "answers_match": answers_match,
            "receipt_reproduced": is_reproducible,
            "tampered_result_with_recomputed_digest_rejected": rejected,
            "python_seconds_per_run": py_seconds,
            "interpreter_seconds_per_run": ref_seconds,
            "python_backend_seconds_per_run": backend_seconds,
            "receipt_verify_seconds": verify_seconds,
        })

    # Negative control: a valid, reproducible graph can still encode the wrong
    # algorithm for the task. Receipts prove replay of the graph, not task intent.
    wrong_task_expected = 6 * 7
    wrong_module = module_for("core.i32.add.checked")
    wrong_inputs = {"x": 6, "y": 7}
    wrong_receipt = make_receipt(wrong_module, graph="main", inputs=wrong_inputs)
    wrong_receipt_problems = verify_receipt(wrong_receipt)
    wrong_graph_result = wrong_receipt["result"]["answer"]
    negative_control = {
        "task": "multiply 6 by 7",
        "expected_task_result": wrong_task_expected,
        "graph_operation": "core.i32.add.checked",
        "graph_result": wrong_graph_result,
        "receipt_reproduced": wrong_receipt_problems == [],
        "task_oracle_detects_wrong_algorithm": wrong_graph_result != wrong_task_expected,
    }

    report = {
        "experiment": "NOVA reproducible computation pilot",
        "version": 1,
        "scope": "20 deterministic i32 arithmetic/comparison cases plus one wrong-algorithm negative control; no LLM invoked",
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "processor": platform.processor(),
            "repeats_per_case": args.repeats,
        },
        "counts": {
            "cases": len(CASES),
            "answers_matching_all_paths": correct,
            "receipts_reproduced": receipt_ok,
            "tampered_results_rejected_after_digest_recalculation": tamper_detected,
        },
        "mean_seconds_per_run": {
            "native_python_oracle": statistics.mean(python_times),
            "nova_reference_interpreter": statistics.mean(interpreter_times),
            "nova_python_backend": statistics.mean(backend_times),
            "receipt_verification": statistics.mean(verify_times),
        },
        "limitations": [
            "No LLM generated the solutions; model accuracy, prompt sensitivity, and token cost are unmeasured.",
            "The Python oracle is a fixed independent implementation of these small operations, not a general Python-program benchmark.",
            "The sample covers only i32 arithmetic and comparisons, not arrays, statistics, loops, contracts, effects, or adversarial model-generated graphs.",
            "Timing is a small CI-runner microbenchmark and is not a language-wide performance comparison.",
            "A receipt proves reproducibility under the declared NOVA implementations, not author identity or truth of the real-world claim.",
        ],
        "negative_control": negative_control,
        "cases": rows,
    }

    Path(args.report).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    if (correct != len(CASES) or receipt_ok != len(CASES) or tamper_detected != len(CASES)
            or not negative_control["receipt_reproduced"]
            or not negative_control["task_oracle_detects_wrong_algorithm"]):
        print("EXPERIMENT FAILED: at least one correctness/reproducibility/tamper check failed.", file=sys.stderr)
        return 1
    print(f"EXPERIMENT PASS: {correct}/{len(CASES)} correct; "
          f"{receipt_ok}/{len(CASES)} receipts reproduced; "
          f"{tamper_detected}/{len(CASES)} tampered results rejected; "
          f"negative control reproduced wrong algorithm as expected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
