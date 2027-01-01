import base64
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from nova.ffi.javascript import JsBinding
from nova.text import parse_text
from nova.wasm import compile_graph


class JsFfiBindingsTests(unittest.TestCase):
    def test_python_descriptor_contract(self):
        b = JsBinding('runNovaProgram', '(program, inputs)=>result', 'copied', 'result')
        b.validate()
        with self.assertRaises(ValueError):
            JsBinding('x', 's', 'bad', 'throw').validate()

    def test_ts_declarations_match_real_binding_surface(self):
        dts = (ROOT / 'web/interop.d.ts').read_text(encoding='utf-8')
        for needle in [
            "export interface NovaBinding",
            "export declare function validateBinding",
            "export declare function describeInterop",
            "export declare function runNovaProgram",
            "export declare function runNovaWasmJob",
            "export declare function instantiateNovaWasm",
            "status: 'complete' | 'partial'",
        ]:
            self.assertIn(needle, dts)

    def test_js_wasm_binding_executes_and_maps_errors_via_node(self):
        node = shutil.which('node')
        self.assertIsNotNone(node, 'node is required for U6-4 JS/WASM binding tests')

        mod = parse_text("""graph main {
  input a: i32
  b: i32 = const 3
  s: i32 = core.i32.add.checked(left: a, right: b)
  out out = s
}
""")
        program = compile_graph(mod, 'main')
        payload = {
            'wasmBase64': base64.b64encode(program.wasm).decode('ascii'),
            'graph': program.graph,
            'params': program.params,
            'outputs': program.outputs,
            'sites': program.sites,
        }

        bad_mod = parse_text("""graph main {
  a: i32 = const 2147483647
  b: i32 = const 1
  s: i32 = core.i32.add.checked(left: a, right: b)
  out out = s
}
""")
        bad_program = compile_graph(bad_mod, 'main')
        bad_payload = {
            'wasmBase64': base64.b64encode(bad_program.wasm).decode('ascii'),
            'graph': bad_program.graph,
            'params': bad_program.params,
            'outputs': bad_program.outputs,
            'sites': bad_program.sites,
        }

        interop = (ROOT / 'web/interop.js').as_posix()
        script = r"""
import fs from 'node:fs';
const data = JSON.parse(fs.readFileSync(0, 'utf8'));
const m = await import('file://' + data.interop);
const desc = m.describeInterop();
m.validateBinding({export:'runNovaProgram', signature:'(program,inputs)=>result', ownership:'copied', error_mode:'result'});
const ok = m.runNovaProgram(data.program, {a: 39});
const bad = m.runNovaProgram(data.bad, {});
const missing = (() => { try { m.validateBinding({export:'', signature:'x'}); return {threw:false}; } catch (e) { return {threw:true, message:String(e.message||e)}; } })();
console.log(JSON.stringify({desc, ok, bad, missing}));
"""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            driver = tmp / 'driver.mjs'
            driver.write_text(script, encoding='utf-8')
            inp = json.dumps({'interop': interop, 'program': payload, 'bad': bad_payload})
            proc = subprocess.run([node, str(driver)], input=inp, capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stdout + '\n' + proc.stderr)
        out = json.loads(proc.stdout.strip())
        self.assertEqual(out['desc']['format'], 'nova.js-interop/0.1')
        self.assertEqual(out['desc']['status'], 'complete')
        self.assertTrue(out['ok']['ok'])
        self.assertEqual(out['ok']['outputs']['out'], 42)
        self.assertFalse(out['bad']['ok'])
        self.assertEqual(out['bad']['error']['code'], 'nova.execution.overflow')
        self.assertIn('overflow', out['bad']['error']['message'].lower())
        self.assertTrue(out['missing']['threw'])
        self.assertIn('export', out['missing']['message'])


if __name__ == '__main__':
    unittest.main()
