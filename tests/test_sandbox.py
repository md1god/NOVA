import json, unittest
from pathlib import Path
from nova.sandbox import SandboxPolicy, run_sandboxed
from nova.errors import NovaError
from nova.core import Capability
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
        grant = Capability("File.Read", scope=str(ROOT))
        out = run_sandboxed(
            CAP_MODULE,
            policy=SandboxPolicy(
                allowed_capability_kinds=frozenset({"File.Read"}),
                budgets=Budgets(file_ops=1),
            ),
            capabilities={"r": grant},
        )
        self.assertEqual(out.get("answer"), 42)

    def test_budget_denies_actual_file_operation(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "value.txt").write_text("ok", encoding="utf-8")
            mod = {
                "format": "nova.graph/0.1",
                "graphs": [{
                    "name": "main",
                    "capabilities": {"f": "File.Read"},
                    "nodes": [
                        {"id": "path", "op": "core.const", "version": 1, "inputs": {},
                         "outputs": {"value": "str"}, "attributes": {"value": "value.txt"}},
                        {"id": "size", "op": "core.const", "version": 1, "inputs": {},
                         "outputs": {"value": "i32"}, "attributes": {"value": 16}},
                        {"id": "read", "op": "core.file.read.bytes", "version": 1,
                         "inputs": {"path": "path.value", "max_bytes": "size.value"},
                         "outputs": {"value": "bytes"}, "attributes": {}, "capability": "f"},
                    ],
                    "outputs": {"result": "read.value"},
                }],
            }
            with self.assertRaises(BudgetExceeded):
                run_sandboxed(
                    mod,
                    policy=SandboxPolicy(
                        allowed_capability_kinds=frozenset({"File.Read"}),
                        budgets=Budgets(file_ops=0),
                    ),
                    capabilities={"f": Capability("File.Read", scope=directory)},
                )

    def test_supplied_unrelated_capabilities_are_filtered(self):
        from unittest.mock import patch
        from nova import sandbox

        extra = Capability("Network.Client", scope="loopback")
        with patch.object(sandbox, "execute_module", return_value={"ok": True}) as execute:
            result = run_sandboxed(
                MODULE,
                policy=SandboxPolicy(allowed_capability_kinds=frozenset({"File.Read"})),
                capabilities={"unrelated": extra},
            )
        self.assertEqual(result, {"ok": True})
        self.assertEqual(execute.call_args.kwargs["capabilities"], {})

    def test_nested_graph_capabilities_are_checked(self):
        mod = {
            "format": "nova.graph/0.1",
            "graphs": [
                {"name": "main", "capabilities": {"nested": "Network.Client"}, "nodes": [
                    {"id": "condition", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "bool"}, "attributes": {"value": True}},
                    {"id": "branch", "op": "core.region.if", "version": 1,
                     "inputs": {"condition": "condition.value"}, "outputs": {"value": "i32"},
                     "attributes": {"then": "trusted", "else": "plain"}},
                ], "outputs": {"answer": "branch.value"}},
                {"name": "trusted", "nodes": [
                    {"id": "value", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                ], "outputs": {"value": "value.value"}},
                {"name": "plain", "nodes": [
                    {"id": "value", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "i32"}, "attributes": {"value": 0}},
                ], "outputs": {"value": "value.value"}},
            ],
        }
        with self.assertRaisesRegex(NovaError, "Sandbox denied"):
            run_sandboxed(mod, policy=SandboxPolicy(allowed_capability_kinds=frozenset()))

    def test_allow_no_capabilities_policy_is_enforced(self):
        with self.assertRaisesRegex(NovaError, "requires at least one"):
            run_sandboxed(MODULE, policy=SandboxPolicy(allow_no_capabilities=False))

    def test_cpu_budget_enforced(self):
        with self.assertRaises(BudgetExceeded):
            run_sandboxed(MODULE, policy=SandboxPolicy(budgets=Budgets(cpu_steps=1)))

    def test_denies_network_capability_kind(self):
        mod = json.loads(json.dumps(CAP_MODULE))
        mod['graphs'][0]['capabilities'] = {'n':'Network.Send'}
        with self.assertRaises(NovaError) as ctx:
            run_sandboxed(mod, policy=SandboxPolicy(allowed_capability_kinds=frozenset({'File.Read'})))
        self.assertIn('Sandbox denied', str(ctx.exception))

    def test_network_budget_is_checked_before_network_effect(self):
        from unittest.mock import patch
        from nova import platform_apis

        mod = {
            "format": "nova.graph/0.1",
            "graphs": [{
                "name": "main",
                "capabilities": {"net": "Network.Client"},
                "nodes": [
                    {"id": "path", "op": "core.const", "version": 1, "inputs": {},
                     "outputs": {"value": "str"}, "attributes": {"value": "/ping"}},
                    {"id": "request", "op": "core.net.http.get", "version": 1,
                     "inputs": {"path": "path.value"}, "outputs": {"value": "str"},
                     "attributes": {}, "capability": "net"},
                ],
                "outputs": {"response": "request.value"},
            }],
        }
        grant = Capability("Network.Client", scope="loopback")
        with patch.object(platform_apis, "http_get_json", side_effect=AssertionError("network effect ran")):
            with self.assertRaises(BudgetExceeded):
                run_sandboxed(
                    mod,
                    policy=SandboxPolicy(
                        allowed_capability_kinds=frozenset({"Network.Client"}),
                        budgets=Budgets(network_ops=0),
                    ),
                    capabilities={"net": grant},
                )

if __name__=='__main__': unittest.main()
