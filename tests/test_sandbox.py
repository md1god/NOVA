import json, unittest
from pathlib import Path
from nova.sandbox import SandboxPolicy, run_sandboxed
from nova.errors import NovaError
from nova.limits import Budgets, BudgetExceeded

ROOT = Path(__file__).resolve().parents[1]
MODULE = json.loads((ROOT/'examples/add.json').read_text())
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
        # policy allows kind and budget allows file op; sandbox should not deny.
        try:
            out = run_sandboxed(CAP_MODULE, policy=SandboxPolicy(allowed_capability_kinds=frozenset({'File.Read'}), budgets=Budgets(file_ops=1)))
            self.assertEqual(out.get('answer'), 42)
        except NovaError as e:
            self.assertNotIn('Sandbox denied', str(e))

    def test_budget_denies_file_op_when_zero(self):
        # capability allowed by policy but budget blocks file op
        with self.assertRaises(BudgetExceeded):
            run_sandboxed(CAP_MODULE, policy=SandboxPolicy(allowed_capability_kinds=frozenset({'File.Read'}), budgets=Budgets(file_ops=0)))

    def test_cpu_budget_enforced(self):
        with self.assertRaises(BudgetExceeded):
            run_sandboxed(MODULE, policy=SandboxPolicy(budgets=Budgets(cpu_steps=1)))

    def test_denies_network_capability_kind(self):
        mod = json.loads(json.dumps(CAP_MODULE))
        mod['graphs'][0]['capabilities'] = {'n':'Network.Send'}
        with self.assertRaises(NovaError) as ctx:
            run_sandboxed(mod, policy=SandboxPolicy(allowed_capability_kinds=frozenset({'File.Read'})))
        self.assertIn('Sandbox denied', str(ctx.exception))

    def test_network_budget_denied(self):
        mod = json.loads(json.dumps(CAP_MODULE))
        mod['graphs'][0]['capabilities'] = {'n':'Network.Send'}
        with self.assertRaises(Exception):
            run_sandboxed(mod, policy=SandboxPolicy(allowed_capability_kinds=frozenset({'Network.Send'}), budgets=Budgets(network_ops=0)))

if __name__=='__main__': unittest.main()
