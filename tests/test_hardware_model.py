import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HardwareModelTests(unittest.TestCase):
    def test_model_workload_deterministic(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        from hardware_model import model_workload
        r1 = model_workload({'core.i32.add.checked': 10, 'core.const': 5}, node_count=15)
        r2 = model_workload({'core.i32.add.checked': 10, 'core.const': 5}, node_count=15)
        self.assertEqual(r1, r2)
        self.assertEqual(r1['format'], 'nova.hardware-model/0.1')
        self.assertEqual(r1['total_nodes'], 15)
        self.assertGreater(r1['area_units'], 0)
        self.assertGreater(r1['energy_nj'], 0)
        self.assertGreater(r1['latency_ns'], 0)
        self.assertGreater(r1['throughput_nodes_per_us'], 0)
        self.assertEqual(r1['memory_bytes'], 15 * 32)

    def test_unknown_ops_use_default_cost(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        from hardware_model import model_workload
        r = model_workload({'some.future.op': 2}, node_count=2)
        self.assertGreater(r['area_units'], 0)

    def test_cli_json_input(self):
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / 'hw_model_input.json'
            inp.write_text(json.dumps({'op_counts': {'core.i32.add.checked': 3}, 'node_count': 3}), encoding='utf-8')
            # run via script using --op-counts-json
            proc = subprocess.run([sys.executable, str(ROOT / 'tools/hardware_model.py'), '--op-counts-json', str(inp)],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data['total_nodes'], 3)
            self.assertEqual(data['memory_bytes'], 96)


if __name__ == '__main__':
    unittest.main()
