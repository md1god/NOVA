import random
import unittest

from nova.core import DEFAULT_LIMITS, Budget, execute_module
from nova.errors import NovaError
from nova.numeric import corr_pearson, permutation_corr, scan_corr_p, scan_corr_r
from nova.text import parse_text


def _data(n=15, k=4, seed=2):
    rnd = random.Random(seed)
    y = [rnd.uniform(0, 5) for _ in range(n)]
    cols = [[v * (j - 1) * 0.3 + rnd.uniform(0, 3) for v in y] for j in range(k)]
    return y, cols, [cols[j][i] for i in range(n) for j in range(k)]


class ScanTests(unittest.TestCase):
    def test_columns_match_single_tests(self):
        y, cols, flat = _data()
        p = scan_corr_p(y, flat, 4, 99, 10, "t", DEFAULT_LIMITS)
        for j, col in enumerate(cols):
            self.assertEqual(p[j], permutation_corr(col, y, 99, 10 + j, "t", DEFAULT_LIMITS))
        r = scan_corr_r(y, flat, 4, "t")
        self.assertEqual(list(r), [corr_pearson(c, y, "t") for c in cols])

    def test_bad_shapes_and_work_limit(self):
        y, _, flat = _data()
        with self.assertRaises(NovaError):
            scan_corr_r(y, flat[:-1], 4, "t")
        with self.assertRaises(NovaError):
            scan_corr_r(y, flat, 0, "t")
        y2, _, flat2 = _data(15, 400)
        with self.assertRaisesRegex(NovaError, "work limit"):
            scan_corr_p(y2, flat2, 400, 99_999, 1, "t", DEFAULT_LIMITS)

    def test_empty_target_rejects_huge_column_count_before_allocation(self):
        # With zero rows, len(matrix) == rows * columns is true for any column
        # count. Reject the invalid correlation input before constructing columns.
        with self.assertRaisesRegex(NovaError, "at least 3"):
            scan_corr_r([], [], 2**31 - 1, "empty-scan")
        with self.assertRaisesRegex(NovaError, "at least 3"):
            scan_corr_p([], [], 2**31 - 1, 1, 0, "empty-scan", DEFAULT_LIMITS)

    def test_budget_counts_columns(self):
        import json
        with open("conformance/valid/scan-corr-family.nova", encoding="utf-8") as stream:
            src = stream.read()
        with open("conformance/valid/scan-corr-family.expected.json", encoding="utf-8") as stream:
            case = json.load(stream)
        module = parse_text(src)
        with self.assertRaisesRegex(NovaError, "work budget"):
            execute_module(module, None, None, case["inputs"], budget=Budget(max_work=1000))


if __name__ == "__main__":
    unittest.main()
