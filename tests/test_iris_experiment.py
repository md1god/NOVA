"""The Iris experiment: NOVA results must match SciPy (values recorded from scipy 1.18) and its receipt must verify."""
import json
import unittest
from pathlib import Path

from nova.core import execute_module, load_module
from nova.pybackend import execute_module_compiled
from nova.receipt import verify_receipt

DIR = Path(__file__).resolve().parent.parent / "examples" / "experiments"
SCIPY_D = {"sepal_length": -2.104197253509822, "sepal_width": 1.8909951696257195,
           "petal_length": -7.898543878307619, "petal_width": -6.816068308715439}
SCIPY_T_INTERVAL_VERSICOLOR = {"sepal_length": (5.7893, 6.0827), "sepal_width": (2.6808, 2.8592),
                               "petal_length": (4.1265, 4.3935), "petal_width": (1.2698, 1.3822)}


class IrisExperiment(unittest.TestCase):
    def test_matches_scipy_and_backends_agree(self):
        module = load_module(DIR / "iris.nova")
        out = execute_module(module)
        self.assertEqual(out, execute_module_compiled(module))
        for name, expected in SCIPY_D.items():
            self.assertAlmostEqual(out[f"d_{name}"], expected, delta=1e-12)
        self.assertAlmostEqual(out["r_petal"], 0.962865431402796, delta=1e-12)  # scipy.stats.pearsonr
        for name, (lo, hi) in SCIPY_T_INTERVAL_VERSICOLOR.items():  # bootstrap CI ~ t-interval for n=50
            blo, bhi = out[f"ci_versicolor_{name}"]
            self.assertAlmostEqual(blo, lo, delta=0.02)
            self.assertAlmostEqual(bhi, hi, delta=0.02)
        floor = 1 / 10000  # smallest p a 9999-permutation test can report; scipy's t-test p-values are all < 1e-14
        self.assertEqual(out["p_raw_order"], [floor] * 4)
        self.assertEqual(out["p_bh"], [floor] * 4)
        self.assertEqual(out["p_bonferroni"], [4 * floor] * 4)

    def test_committed_receipt_verifies(self):
        receipt = json.loads((DIR / "iris.receipt.json").read_text())
        self.assertEqual(verify_receipt(receipt), [])
        receipt["outputs"]["p_petal"] = 0.5
        self.assertNotEqual(verify_receipt(receipt), [])  # tampering is caught


if __name__ == "__main__":
    unittest.main()
