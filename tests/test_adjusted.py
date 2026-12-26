import unittest

from nova.core import validate_module
from nova.errors import NovaError
from nova.text import parse_text

HEAD = """module t
graph main {
  adjusted_only
  input x: f64[]
  input y: f64[]
  b: i32 = const 19
  seed: i32 = const 3
  p: f64 = core.stats.permutation_test.corr(x: x, y: y, permutations: b, seed: seed)
"""


def _check(body):
    validate_module(parse_text(HEAD + body + "}\n"))


class AdjustedOnlyTests(unittest.TestCase):
    def test_raw_p_output_is_rejected(self):
        with self.assertRaisesRegex(NovaError, "unadjusted p-value"):
            _check("  out p = p\n")

    def test_taint_propagates_through_arithmetic(self):
        with self.assertRaisesRegex(NovaError, "unadjusted p-value"):
            _check("  t: f64 = core.f64.add(left: p, right: p)\n  out t = t\n")

    def test_adjusted_p_is_accepted(self):
        _check("  ps: f64[] = core.f64a.append(array: x, value: p)\n"
               "  q: f64[] = core.stats.p_adjust.bonferroni(p: ps)\n  out q = q\n")

    def test_unrelated_outputs_are_accepted(self):
        _check("  m: f64 = core.f64a.mean(array: x)\n  out m = m\n")

    def test_without_the_declaration_raw_p_is_allowed(self):
        validate_module(parse_text(HEAD.replace("  adjusted_only\n", "") + "  out p = p\n}\n"))

    def test_fisher_and_chi_square_outputs_are_raw_p_values(self):
        for op in ("core.stats.fisher_exact", "core.stats.chi_square"):
            source = f"""module raw_p
graph main {{
  adjusted_only
  a: i32 = const 1
  b: i32 = const 9
  c: i32 = const 9
  d: i32 = const 1
  p: f64 = {op}(a: a, b: b, c: c, d: d)
  out p = p
}}
"""
            with self.subTest(op=op), self.assertRaisesRegex(NovaError, "unadjusted p-value"):
                validate_module(parse_text(source))

    def test_raw_p_value_cannot_escape_through_a_conditional_region(self):
        source = """module region_raw_p
graph raw_branch {
  a: i32 = const 1
  b: i32 = const 9
  c: i32 = const 9
  d: i32 = const 1
  p: f64 = core.stats.fisher_exact(a: a, b: b, c: c, d: d)
  out value = p
}
graph clean_branch {
  value: f64 = const 0.5
  out value = value
}
graph main {
  adjusted_only
  choose: bool = const false
  result: f64 = core.region.if(condition: choose, @then: raw_branch, @else: clean_branch)
  out result = result
}
"""
        with self.assertRaisesRegex(NovaError, "unadjusted p-value"):
            validate_module(parse_text(source))

    def test_value_must_be_true(self):
        module = parse_text(HEAD + "  out p = p\n}\n")
        module["graphs"][0]["adjusted_only"] = False
        with self.assertRaisesRegex(NovaError, "adjusted_only must be true"):
            validate_module(module)


if __name__ == "__main__":
    unittest.main()
