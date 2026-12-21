"""Worked example: a verifiable counterexample to Euler's prime-generating polynomial."""
import copy
import math
import subprocess
import sys
import unittest
from pathlib import Path

from nova.receipt import make_receipt, verify_receipt

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / "examples" / "generators" / "euler_primes.py"
EXAMPLE = ROOT / "examples" / "euler_primes.nova"


def generate(limit: int) -> str:
    return subprocess.run([sys.executable, "-I", str(GEN), str(limit)], check=True,
                          capture_output=True, text=True).stdout


def is_prime(v: int) -> bool:
    return v > 1 and all(v % d for d in range(2, math.isqrt(v) + 1))


class EulerDiscoveryTests(unittest.TestCase):
    def test_checked_in_example_matches_generator(self):
        self.assertEqual(EXAMPLE.read_text(encoding="utf-8"), generate(45))

    def test_witness_matches_independent_check(self):
        expected = next(n for n in range(46) if not is_prime(n * n + n + 41))
        self.assertEqual(expected, 40)
        receipt = make_receipt(str(EXAMPLE))
        self.assertEqual(receipt["result"], {"witness": expected})
        self.assertEqual(verify_receipt(receipt), [])

    def test_no_counterexample_below_40(self):
        from nova.text import parse_text
        receipt = make_receipt(parse_text(generate(39)))
        self.assertEqual(receipt["result"], {"witness": -1})
        self.assertEqual(verify_receipt(receipt), [])

    def test_forged_witness_rejected(self):
        from nova.receipt import digest
        forged = copy.deepcopy(make_receipt(str(EXAMPLE)))
        forged["result"]["witness"] = 41
        forged["digests"]["result"] = digest(forged["result"])
        self.assertTrue(verify_receipt(forged))


if __name__ == "__main__":
    unittest.main()
