import json, unittest
from pathlib import Path
from nova.sandbox import SandboxPolicy, run_sandboxed
from nova.errors import NovaError

ROOT = Path(__file__).resolve().parents[1]
MODULE = json.loads((ROOT/'examples/add.json').read_text())

# make a capability-declaring variant by adding a declared capability (no node uses it; policy should still deny by host rule)
CAP_MODULE = json.loads(json.dumps(MODULE))
CAP_MODULE['graphs'][0]['capabilities'] = {'r':'File.Read'}

class SandboxTests(unittest.TestCase):
    def test_allows_pure_module(self):
        out = run_sandboxed(MODULE, policy=SandboxPolicy())
        self.assertEqual(out.get('answer'), 42)

    def test_denies_capability_kind(self):
        with self.assertRaises(NovaError) as ctx:
            run_sandboxed(CAP_MODULE, policy=SandboxPolicy(allowed_capability_kinds=frozenset()))
        self.assertIn('Sandbox denied', str(ctx.exception))

    def test_allowlisted_kind_passes_policy_check(self):
        # policy allows kind; capability may still be unused. No sandbox denial.
        try:
            out = run_sandboxed(CAP_MODULE, policy=SandboxPolicy(allowed_capability_kinds=frozenset({'File.Read'})))
            self.assertEqual(out.get('answer'), 42)
        except NovaError as e:
            self.assertNotIn('Sandbox denied', str(e))

if __name__=='__main__': unittest.main()
