import os, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
CARGO = Path.home() / ".cargo" / "bin" / "cargo"
MANIFEST = ROOT / "bootstrap" / "compiler_rs" / "Cargo.toml"
NOVA_COMPILER = ROOT / "bootstrap" / "nova" / "compiler_subset_graph.nova"

SOURCES = [
    "module m\ngraph main {\n  a: i32 = const 1\n  out r = a\n}\n",
    # non-fixture
    "module nf_const\ngraph main {\n  x: i32 = const -7\n  t: bool = const true\n  f: bool = const false\n  out v = x\n}\n",
]

class CompilerSubsetGraphConstTests(unittest.TestCase):
    def test_nova_compiler_program_parses(self):
        import sys
        if str(SRC) not in sys.path:
            sys.path.insert(0, str(SRC))
        from nova.text import parse_text
        mod = parse_text(NOVA_COMPILER.read_text(encoding="utf-8"))
        self.assertEqual(mod["module"], "nova_compiler_graph")

    def test_const_only_graphs_match_rust_byte_for_byte(self):
        import sys
        if str(SRC) not in sys.path:
            sys.path.insert(0, str(SRC))
        from nova.text import parse_text
        from nova.core import execute_module
        mod = parse_text(NOVA_COMPILER.read_text(encoding="utf-8"))
        for src in SOURCES:
            with self.subTest(src=src[:40]):
                rust = subprocess.run(
                    [str(CARGO), "run", "--quiet", "--manifest-path", str(MANIFEST)],
                    input=src, text=True, capture_output=True, check=True,
                ).stdout.strip()
                nova = execute_module(mod, "main", {}, {"source": src})["json"]
                self.assertEqual(nova, rust)

if __name__ == "__main__":
    unittest.main()
