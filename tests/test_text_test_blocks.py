import json, subprocess, sys, unittest
from pathlib import Path
from unittest.mock import patch
from nova.text import parse_text, collect_tests

ROOT = Path(__file__).resolve().parents[1]

class TextTestBlocksTests(unittest.TestCase):
    def test_collect_and_parse_strip(self):
        src = (ROOT / "examples/test_blocks.nova").read_text()
        tests = collect_tests(src)
        self.assertEqual(len(tests), 1)
        self.assertEqual(tests[0]["name"], "adds")
        # parse_text ignores test blocks
        mod = parse_text(src)
        self.assertEqual(len(mod["graphs"]), 1)

    def test_source_unicode_preflight_precedes_test_block_scan(self):
        with patch("nova.text.collect_tests", side_effect=AssertionError("test scan ran too early")):
            with self.assertRaisesRegex(Exception, "valid Unicode scalar"):
                parse_text("\ud800")

    def test_parse_rejects_unterminated_test_block(self):
        src = (ROOT / "examples/test_blocks.nova").read_text(encoding="utf-8")
        src = src.rsplit('test "adds" {', 1)[0] + "\n".join([
            'test "unfinished" {',
            "  graph main",
            "  expect result = 5",
        ])
        with self.assertRaisesRegex(Exception, "unterminated test"):
            parse_text(src)

    def test_graph_fingerprint_unchanged(self):
        src = (ROOT / "examples/test_blocks.nova").read_text()
        with_test = parse_text(src)
        without = parse_text("""module demo
graph main {
  x: i32 = const 2
  y: i32 = const 3
  s: i32 = core.i32.add.checked(left: x, right: y)
  out result = s
}
""")
        self.assertEqual(json.dumps(with_test, sort_keys=True), json.dumps(without, sort_keys=True))

    def test_nova_test_command(self):
        proc = subprocess.run([sys.executable, "-m", "nova.cli", "test", str(ROOT/"examples/test_blocks.nova")], capture_output=True, text=True, cwd=str(ROOT), env={**__import__("os").environ, "PYTHONPATH": str(ROOT/"src")})
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("1/1 passed", proc.stdout)

if __name__ == "__main__":
    unittest.main()
