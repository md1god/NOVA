import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args, cwd=None):
    env = os.environ.copy()
    env.pop('PYTHONPATH', None)
    return subprocess.run([sys.executable, str(ROOT / 'tools' / 'nova_project.py'), *args],
                          capture_output=True, text=True, env=env, cwd=cwd)


class ProjectWorkflowTests(unittest.TestCase):
    def test_project_wizard_init_creates_manifest_and_entry(self):
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / 'demo'
            r = run_cli('init', str(proj), '--name', 'demo')
            self.assertEqual(r.returncode, 0, r.stderr)
            manifest = json.loads(r.stdout)
            self.assertEqual(manifest['format'], 'nova.project/0.1')
            self.assertEqual(manifest['name'], 'demo')
            self.assertTrue((proj / 'nova.project.json').exists())
            self.assertTrue((proj / 'src' / 'main.nova.json').exists())
            # manifest is loadable
            loaded = json.loads((proj / 'nova.project.json').read_text())
            self.assertEqual(loaded['entry'], 'src/main.nova.json')

    def test_build_run_debug_workflows(self):
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / 'demo'
            r = run_cli('init', str(proj), '--name', 'demo')
            self.assertEqual(r.returncode, 0, r.stderr)

            b = run_cli('build', str(proj))
            self.assertEqual(b.returncode, 0, b.stderr)
            build = json.loads(b.stdout)
            self.assertEqual(build['format'], 'nova.build/0.1')
            self.assertEqual(build['status'], 'ok')
            self.assertIn('main', build['graphs'])
            self.assertTrue((proj / 'build' / 'build.json').exists())

            rn = run_cli('run', str(proj))
            self.assertEqual(rn.returncode, 0, rn.stderr)
            run = json.loads(rn.stdout)
            self.assertEqual(run['format'], 'nova.run/0.1')
            self.assertEqual(run['status'], 'ok')
            self.assertEqual(run['outputs']['out'], 3)

            dbg = run_cli('debug', str(proj))
            self.assertEqual(dbg.returncode, 0, dbg.stderr)
            debug = json.loads(dbg.stdout)
            self.assertEqual(debug['format'], 'nova.debug/0.1')
            self.assertEqual(debug['status'], 'ok')
            self.assertIn('schedule_inspection', debug)
            self.assertEqual(debug['schedule_inspection']['order'][0], 'a')

    def test_package_ui_command_and_web_page(self):
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / 'demo'
            r = run_cli('init', str(proj), '--name', 'demo')
            self.assertEqual(r.returncode, 0, r.stderr)
            # create a fake local registry entry to show package UI lists packages
            reg = proj / '.nova' / 'registry'
            reg.mkdir(parents=True)
            (reg / 'hello-1.0.0.json').write_text(json.dumps({
                'name': 'hello', 'version': '1.0.0', 'digest': 'abc123'
            }), encoding='utf-8')
            p = run_cli('package-ui', str(proj))
            self.assertEqual(p.returncode, 0, p.stderr)
            idx = json.loads(p.stdout)
            self.assertEqual(idx['format'], 'nova.package-ui/0.1')
            self.assertEqual(len(idx['packages']), 1)
            self.assertEqual(idx['packages'][0]['name'], 'hello')
            # static package UI page exists
            page = (ROOT / 'web' / 'package-ui.html').read_text(encoding='utf-8')
            self.assertIn('NOVA Package UI', page)
            self.assertIn('nova.package-ui/0.1', page)


if __name__ == '__main__':
    unittest.main()