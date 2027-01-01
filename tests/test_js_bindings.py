import unittest
from pathlib import Path

from nova.ffi.javascript import JsBinding

ROOT = Path(__file__).resolve().parents[1]

class JsBindingTests(unittest.TestCase):
    def test_valid(self):
        JsBinding('runModule', '(bytes,inputs)=>result', 'copied', 'throw').validate()

    def test_invalid(self):
        with self.assertRaises(ValueError):
            JsBinding('x','s','bad','throw').validate()

    def test_interop_js_and_ts_exist(self):
        self.assertTrue((ROOT / 'web/interop.js').exists())
        dts = (ROOT / 'web/interop.d.ts').read_text()
        self.assertIn('export interface NovaBinding', dts)
        self.assertIn('export declare function validateBinding', dts)
        self.assertIn('export declare function describeInterop', dts)

    def test_wasm_binding_surface_real_call(self):
        # Real WASM binding surface call.
        from nova.wasm import execute_module_wasm
        mod = {'format':'nova.graph/0.1','module':'m','graphs':[{'name':'main','nodes':[
            {'id':'a','op':'core.const','version':1,'inputs':{},'outputs':{'value':'i32'},'attributes':{'value':2}},
            {'id':'b','op':'core.const','version':1,'inputs':{},'outputs':{'value':'i32'},'attributes':{'value':3}},
            {'id':'s','op':'core.i32.add.checked','version':1,'inputs':{'left':'a.value','right':'b.value'},'outputs':{'value':'i32'}},
        ],'outputs':{'out':'s.value'}}]}
        self.assertEqual(execute_module_wasm(mod)['out'], 5)

    def test_js_interop_real_call_via_node(self):
        import subprocess, shutil, json
        node = shutil.which('node')
        if not node:
            self.skipTest('node not available')
        js = (ROOT / 'web/interop.js').as_posix()
        code = (
            "const m = await import('file://' + process.argv[1]);"
            "console.log(JSON.stringify({ok: m.validateBinding({export:'run',signature:'()'}), d: m.describeInterop().format}));"
        )
        proc = subprocess.run([node, '--input-type=module', '-e', code, js], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout.strip())
        self.assertTrue(out['ok'])
        self.assertEqual(out['d'], 'nova.js-interop/0.1')

if __name__ == '__main__':
    unittest.main()
