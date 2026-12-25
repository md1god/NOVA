import json
import math
import sys
import threading
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    # Safe fallback for running from a clean checkout without editable install.
    sys.path.insert(0, str(SRC))

from nova.core import execute_module, validate_module  # noqa: E402
from nova.numeric import corr_pearson, mean, var_sample  # noqa: E402
from nova.obs import read_archive  # noqa: E402


def _small_module():
    return {
        "format": "nova.graph/0.1",
        "graphs": [
            {
                "name": "main",
                "nodes": [
                    {
                        "id": "x",
                        "op": "core.input",
                        "version": 1,
                        "inputs": {},
                        "outputs": {"value": "i32"},
                        "attributes": {},
                    },
                    {
                        "id": "y",
                        "op": "core.i32.add.checked",
                        "version": 1,
                        "inputs": {"left": "x.value", "right": "x.value"},
                        "outputs": {"value": "i32"},
                        "attributes": {},
                    },
                ],
                "outputs": {"sum": "y.value"},
            }
        ],
    }


def _small_archive():
    return {
        "format": "NOVA-OBS-ARCHIVE/0.1",
        "formatVersion": 1,
        "producer": {"name": "NOVA", "repository": "https://github.com/md1god/NOVA", "adapter": "test"},
        "project": {"id": "p1", "name": "nogil-smoke"},
        "exportedAt": "2026-12-25T00:00:00Z",
        "recordCount": 1,
        "observations": [
            {
                "id": "obs-1",
                "format": "NOVA-OBS/0.1",
                "kind": "observation",
                "modality": ["numeric"],
                "title": "t",
                "observedAt": "2026-12-25T00:00:00Z",
                "source": {"sensor": "s"},
                "conditions": {},
                "raw": {"samples": [1.0, 2.0, 3.0]},
                "measurements": {},
                "hypothesis": None,
                "analysis": None,
                "references": [],
                "tags": [],
                "limitations": [],
                "provenance": {},
            }
        ],
        "compatibility": {"novaCoreGraph": False, "note": "data only"},
    }


def _run_threads(fn, n=8):
    results = [None] * n
    errors = []

    def target(i):
        try:
            results[i] = fn()
        except Exception as exc:  # pragma: no cover - failure path
            errors.append(exc)

    threads = [threading.Thread(target=target, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if errors:
        raise errors[0]
    return results


class NoGilCompatSmokeTests(unittest.TestCase):
    def test_gil_status_probe_is_non_fatal(self):
        # Informational probe only: test must not assume a free-threaded build.
        if hasattr(sys, "_is_gil_enabled"):
            value = sys._is_gil_enabled()
            self.assertIsInstance(value, bool)
        if hasattr(sys, "get_int_max_str_digits"):
            self.assertIsInstance(sys.get_int_max_str_digits(), int)

    def test_numeric_pure_functions_are_deterministic_under_threads(self):
        x = (1.0, 2.0, 3.0, 4.0, 5.0)
        y = (2.0, 4.0, 6.0, 8.0, 10.0)
        expected = {
            "mean": mean(x, "x"),
            "var": var_sample(x, "x"),
            "corr": corr_pearson(x, y, "corr"),
        }

        def compute():
            return {
                "mean": mean(x, "x"),
                "var": var_sample(x, "x"),
                "corr": corr_pearson(x, y, "corr"),
            }

        results = _run_threads(compute, n=12)
        for got in results:
            self.assertEqual(got.keys(), expected.keys())
            for key in expected:
                self.assertTrue(math.isclose(got[key], expected[key], rel_tol=0, abs_tol=0))

    def test_obs_read_archive_is_deterministic_under_threads(self):
        data = json.dumps(_small_archive(), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        expected = read_archive(data)

        results = _run_threads(lambda: read_archive(data), n=12)
        for got in results:
            self.assertEqual(got, expected)

    def test_validate_and_execute_pure_graph_are_deterministic_under_threads(self):
        module = _small_module()
        expected_order = validate_module(module)

        def run_once():
            order = validate_module(module)
            out = execute_module(module, "main", inputs={"x": 21})
            return order, out

        results = _run_threads(run_once, n=8)
        for order, out in results:
            self.assertEqual(order, expected_order)
            self.assertEqual(out, {"sum": 42})


if __name__ == "__main__":
    unittest.main()
