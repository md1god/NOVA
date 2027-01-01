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
            # publish through the real LocalRegistry layout used by packages.py
            reg = proj / '.nova' / 'registry'
            code = (
                "import sys; sys.path.insert(0, 'src'); "
                "from nova.packages import LocalRegistry, PackageManifest; "
                f"print(LocalRegistry({str(reg)!r}).publish(PackageManifest('hello', '1.0.0', ('dep@2.0.0',)))['digest'])"
            )
            pub = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(pub.returncode, 0, pub.stderr)
            digest = pub.stdout.strip()
            p = run_cli('package-ui', str(proj))
            self.assertEqual(p.returncode, 0, p.stderr)
            idx = json.loads(p.stdout)
            self.assertEqual(idx['format'], 'nova.package-ui/0.1')
            self.assertEqual(idx['packages'], [{
                'name': 'hello', 'version': '1.0.0', 'deps': ['dep@2.0.0'], 'digest': digest,
            }])
            # static package UI page exists
            page = (ROOT / 'web' / 'package-ui.html').read_text(encoding='utf-8')
            self.assertIn('NOVA Package UI', page)
            self.assertIn('nova.package-ui/0.1', page)

    def test_manifest_entry_and_out_dir_cannot_escape_project(self):
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / 'demo'
            r = run_cli('init', str(proj), '--name', 'demo')
            self.assertEqual(r.returncode, 0, r.stderr)
            manifest_path = proj / 'nova.project.json'
            base = json.loads(manifest_path.read_text(encoding='utf-8'))

            outside = Path(td) / 'outside.nova.json'
            outside.write_text(json.dumps({'format': 'nova.graph/0.1', 'module': 'x', 'graphs': []}), encoding='utf-8')
            for bad_entry in ('../outside.nova.json', str(outside)):
                m = dict(base)
                m['entry'] = bad_entry
                manifest_path.write_text(json.dumps(m), encoding='utf-8')
                b = run_cli('build', str(proj))
                self.assertNotEqual(b.returncode, 0)
                self.assertIn('entry', b.stderr)

            m = dict(base)
            m['build'] = {'out_dir': '../escaped'}
            manifest_path.write_text(json.dumps(m), encoding='utf-8')
            b = run_cli('build', str(proj))
            self.assertNotEqual(b.returncode, 0)
            self.assertIn('build.out_dir', b.stderr)
            self.assertFalse((Path(td) / 'escaped').exists())

            bad_init = run_cli('init', str(Path(td) / 'bad'), '--name', 'bad', '--entry', '../escaped.json')
            self.assertNotEqual(bad_init.returncode, 0)
            self.assertFalse((Path(td) / 'escaped.json').exists())


if __name__ == '__main__':
    unittest.main()