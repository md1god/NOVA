import random, unittest
from nova.core import validate_module
from nova.sandbox import run_sandboxed

class FuzzSandboxEscapeTests(unittest.TestCase):
    def test_random_invalid_modules_fail_closed(self):
        rng = random.Random(0)
        for _ in range(50):
            bad = {"format":"nova.graph/0.1","module":"m","graphs":[{"name":"main","nodes":[{"id":"x","op":"core.nope","version":1,"inputs":{},"outputs":{"value":"i32"},"attributes":{"value":rng.randint(-9,9)}}],"outputs":{"out":"x.value"}}]}
            with self.assertRaises(Exception):
                validate_module(bad)

    def test_sandbox_blocks_capability_escalation(self):
        mod = {"format":"nova.graph/0.1","module":"m","graphs":[{"name":"main","capabilities":["trace"],"nodes":[{"id":"t","op":"core.i32.trace","version":1,"inputs":{},"outputs":{"value":"i32"},"attributes":{"value":1}}],"outputs":{"out":"t.value"}}]}
        with self.assertRaises(Exception):
            run_sandboxed(mod, graph="main", allowed_capabilities=[])

    def test_no_path_escape_file_read(self):
        mod = {"format":"nova.graph/0.1","module":"m","graphs":[{"name":"main","capabilities":["file_read"],"nodes":[
            {"id":"p","op":"core.const","version":1,"inputs":{},"outputs":{"value":"str"},"attributes":{"value":"../secret.txt"}},
            {"id":"r","op":"core.file.read","version":1,"inputs":{"path":"p.value"},"outputs":{"value":"str"}}
        ],"outputs":{"out":"r.value"}}]}
        with self.assertRaises(Exception):
            run_sandboxed(mod, graph="main", allowed_capabilities=["file_read"], file_read_root="/tmp/nova-sandbox-root")

if __name__=='__main__': unittest.main()
