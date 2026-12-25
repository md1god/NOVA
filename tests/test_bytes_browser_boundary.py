"""Browser verifier boundary: bytes is an intended unsupported surface (fail closed).

The Python receipt may be produced (bytes is supported by Python core), but the
JavaScript/browser verifier must report the receipt as unsupported, never verified.
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from nova.receipt import make_receipt
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")


def _run_js(receipts: dict, details: bool = False) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        for name, receipt in receipts.items():
            text = receipt if isinstance(receipt, str) else json.dumps(receipt)
            (Path(tmp) / f"{name}.json").write_text(text, encoding="utf-8")
        command = [NODE, str(ROOT / "tests" / "js" / "verify_many.mjs"), tmp]
        if details:
            command.append("--details")
        out = subprocess.run(command, capture_output=True, text=True, check=True)
    return {k[:-5]: v for k, v in json.loads(out.stdout).items()}


@unittest.skipUnless(NODE, "node is not installed")
class BytesBrowserBoundaryTests(unittest.TestCase):
    def test_bytes_receipt_is_unsupported_not_verified(self):
        module = parse_text(
            "module m\n"
            "graph main {\n"
            "  a: bytes = const [72, 101, 108, 108, 111]\n"
            "  n: i32 = core.bytes.len(value: a)\n"
            "  out a = a\n"
            "  out n = n\n"
            "}\n"
        )
        receipt = make_receipt(module)
        got = _run_js({"bytes": receipt}, details=True)["bytes"]
        self.assertEqual(got["status"], "unsupported")
        self.assertTrue(any("bytes" in str(p).lower() for p in got["problems"]))

    def test_bytes_op_receipt_is_unsupported_not_verified(self):
        module = parse_text(
            "module m\n"
            "graph main {\n"
            "  a: bytes = const [1, 2]\n"
            "  b: bytes = const [1, 2]\n"
            "  eq: bool = core.bytes.eq(left: a, right: b)\n"
            "  out eq = eq\n"
            "}\n"
        )
        receipt = make_receipt(module)
        got = _run_js({"bytes_op": receipt}, details=True)["bytes_op"]
        self.assertEqual(got["status"], "unsupported")


if __name__ == "__main__":
    unittest.main()
