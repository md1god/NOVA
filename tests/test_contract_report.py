import unittest

from nova.contracts import contract_report
from nova.text import parse_text


def report(body):
    return contract_report(parse_text("module m\ngraph g {\n input n: i32\n zero: i32 = const 0\n"
                                      + body + " out r = n\n}\n"))[0]


class ContractReport(unittest.TestCase):
    def test_no_contract_is_visible(self):
        self.assertEqual(report("")["status"], "no-ensures")

    def test_precondition_alone_claims_nothing_about_the_result(self):
        got = report(" ok: bool = core.i32.gt(left: n, right: zero)\n require ok\n")
        self.assertEqual((got["status"], got["requires"]), ("no-ensures", ["ok"]))

    def test_literal_ensure_is_flagged(self):
        got = report(" yes: bool = const true\n ensure yes\n")
        self.assertEqual((got["status"], got["constant"]), ("constant-ensures", ["yes"]))

    def test_computed_ensure(self):
        got = report(" ok: bool = core.i32.gt(left: n, right: zero)\n ensure ok\n")
        self.assertEqual(got["status"], "has-ensures")
