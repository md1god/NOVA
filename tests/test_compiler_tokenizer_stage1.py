import json, os, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nova.text import parse_text
from nova.core import execute_module

CARGO = Path.home() / ".cargo" / "bin" / "cargo"
MANIFEST = ROOT / "bootstrap" / "compiler_rs" / "Cargo.toml"
NOVA_TOKENIZER = ROOT / "bootstrap" / "nova" / "compiler_subset.nova"

# Stage-1 supported sources: module/graph/end structure only.
# Missing token kinds (not yet supported by NOVA tokenizer): input, const, call, out,
# comments, and rejected-input parity.
SUPPORTED_SOURCES = [
    "module m\ngraph g {\n}\n",
    "module hello\ngraph main {\n}\n",
    # non-fixture source (not in repo fixtures)
    "module demo_tokenizer\ngraph empty_graph {\n}\n",
    "module a_b2\ngraph Z9 {\n}\n",
]

class CompilerTokenizerStage1Tests(unittest.TestCase):
    def test_nova_tokenizer_program_parses(self):
        mod = parse_text(NOVA_TOKENIZER.read_text(encoding="utf-8"))
        self.assertEqual(mod["module"], "nova_compiler_tokenizer")

    def test_nova_tokenizer_matches_rust_for_supported_sources(self):
        mod = parse_text(NOVA_TOKENIZER.read_text(encoding="utf-8"))
        for src in SUPPORTED_SOURCES:
            with self.subTest(src=src[:30]):
                nova = execute_module(mod, "main", {}, {"source": src})["json"]
                rust = subprocess.run(
                    [str(CARGO), "run", "--quiet", "--manifest-path", str(MANIFEST), "--", "--tokenize"],
                    input=src, text=True, capture_output=True, check=True,
                ).stdout.strip()
                self.assertEqual(nova, rust)
                # also ensure it's valid JSON token list
                parsed = json.loads(nova)
                self.assertIsInstance(parsed, list)
                self.assertEqual(parsed[0]["kind"], "module")
                self.assertEqual(parsed[-1]["kind"], "end")

    def test_rust_tokenizer_cli_mode_exists(self):
        p = subprocess.run(
            [str(CARGO), "run", "--quiet", "--manifest-path", str(MANIFEST), "--", "--tokenize"],
            input="module m\ngraph g {\n}\n", text=True, capture_output=True, check=True,
        )
        self.assertIn('"kind":"module"', p.stdout)

if __name__ == "__main__":
    unittest.main()
