import unittest
from contextlib import redirect_stderr
from io import StringIO
from unittest.mock import patch

from nova.contracts import main as contracts_main
from nova.core import NovaError, execute_module
from nova.pybackend import execute_module_compiled
from nova.text import parse_text

PROGRAM = """module c
graph main {
  input n: i32
  zero: i32 = const 0
  positive: bool = core.i32.gt(left: n, right: zero)
  require positive
  doubled: i32 = core.i32.add.checked(left: n, right: n)
  small: bool = core.i32.lt(left: doubled, right: limit)
  limit: i32 = const 100
  ensure small
  out result = doubled
}
"""


def both(inputs):
    module = parse_text(PROGRAM)
    return execute_module(module, None, None, inputs), execute_module_compiled(module, None, None, inputs)


class Contracts(unittest.TestCase):
    def test_invalid_path_read_is_reported_as_nova_error(self):
        stderr = StringIO()
        with patch("pathlib.Path.open", side_effect=ValueError("embedded null byte")):
            with redirect_stderr(stderr):
                status = contracts_main(["bad\x00path"])
        self.assertEqual(status, 2)
        self.assertIn("NOVA error: Invalid module path", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_holds(self):
        self.assertEqual(both({"n": 7}), ({"result": 14}, {"result": 14}))

    def test_precondition_and_postcondition_fail_closed_on_both_backends(self):
        module = parse_text(PROGRAM)
        for inputs, needle in (({"n": -1}, "precondition failed: positive"),
                               ({"n": 60}, "postcondition failed: small")):
            for run in (execute_module, execute_module_compiled):
                with self.subTest(inputs=inputs, run=run.__name__), self.assertRaises(NovaError) as ctx:
                    run(module, None, None, inputs)
                self.assertIn(needle, str(ctx.exception))

    def test_precondition_stops_before_later_failures(self):
        module = parse_text("""module c
graph main {
  input d: i32
  zero: i32 = const 0
  ok: bool = core.i32.ne(left: d, right: zero)
  require ok
  one: i32 = const 1
  q: i32 = core.i32.div.checked(left: one, right: d)
  out q = q
}
""")
        for run in (execute_module, execute_module_compiled):
            with self.assertRaises(NovaError) as ctx:
                run(module, None, None, {"d": 0})
            self.assertIn("precondition failed", str(ctx.exception))  # not "division by zero"

    def test_validation_rules(self):
        base = parse_text(PROGRAM)
        for key, value, needle in (
            ("requires", ["doubled"], "must be a bool node"),
            ("requires", ["nope"], "unknown node"),
            ("ensures", ["small", "small"], "duplicate"),
            ("ensures", "small", "array of node ids"),
            ("requires", [5], "unknown node"),
        ):
            module = {**base, "graphs": [{**base["graphs"][0], key: value}]}
            with self.subTest(key=key, value=value), self.assertRaises(NovaError) as ctx:
                execute_module(module, None, None, {"n": 1})
            self.assertIn(needle, str(ctx.exception))

    def test_text_rejects_duplicate_and_bad_syntax(self):
        for line in ("require positive\n  require positive", "require 5x"):
            with self.assertRaises(NovaError):
                parse_text(PROGRAM.replace("require positive", line, 1))


if __name__ == "__main__":
    unittest.main()
