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


def valid_module(module='x'):
    return {'format': 'nova.graph/0.1', 'module': module, 'graphs': []}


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
                f"registry = LocalRegistry({str(reg)!r}); "
                "print(registry.publish(PackageManifest('hello', '1.0.0', ('dep@2.0.0',)))['digest']); "
                "print(registry.publish(PackageManifest('other', '2.0.0', ()))['digest'])"
            )
            pub = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(pub.returncode, 0, pub.stderr)
            digest_hello, digest_other = pub.stdout.split()
            # verify the real LocalRegistry published layout exists on disk
            meta = reg / 'manifests' / 'hello' / '1.0.0.json'
            self.assertTrue(meta.is_file())
            meta_data = json.loads(meta.read_text(encoding='utf-8'))
            self.assertEqual(meta_data['digest'], digest_hello)
            self.assertEqual(meta_data['name'], 'hello')
            self.assertEqual(meta_data['version'], '1.0.0')
            self.assertTrue((reg / 'cache' / digest_hello).is_file())
            p = run_cli('package-ui', str(proj))
            self.assertEqual(p.returncode, 0, p.stderr)
            idx = json.loads(p.stdout)
            self.assertEqual(idx['format'], 'nova.package-ui/0.1')
            self.assertEqual(idx['packages'], [
                {'name': 'hello', 'version': '1.0.0', 'deps': ['dep@2.0.0'], 'digest': digest_hello},
                {'name': 'other', 'version': '2.0.0', 'deps': [], 'digest': digest_other},
            ])
            # static package UI page exists
            page = (ROOT / 'web' / 'package-ui.html').read_text(encoding='utf-8')
            self.assertIn('NOVA Package UI', page)
            self.assertIn('nova.package-ui/0.1', page)

    def test_manifest_entry_and_out_dir_cannot_escape_project(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            proj = td_path / 'demo'
            r = run_cli('init', str(proj), '--name', 'demo')
            self.assertEqual(r.returncode, 0, r.stderr)
            manifest_path = proj / 'nova.project.json'
            base = json.loads(manifest_path.read_text(encoding='utf-8'))

            outside = td_path / 'outside.nova.json'
            outside.write_text(json.dumps(valid_module()), encoding='utf-8')
            outside_dir = td_path / 'escaped_out'
            bad_entries = ('../outside.nova.json', str(outside), 'src/../src/main.nova.json', 'src/../../outside.nova.json')
            for bad_entry in bad_entries:
                with self.subTest(command='build', entry=bad_entry):
                    m = dict(base)
                    m['entry'] = bad_entry
                    manifest_path.write_text(json.dumps(m), encoding='utf-8')
                    b = run_cli('build', str(proj))
                    self.assertNotEqual(b.returncode, 0)
                    self.assertIn('entry', b.stderr)
                with self.subTest(command='package-ui', entry=bad_entry):
                    p = run_cli('package-ui', str(proj))
                    self.assertNotEqual(p.returncode, 0)
                    self.assertIn('entry', p.stderr)

            bad_out_dirs = ('../escaped', str(outside_dir), 'build/../build', 'build/../../escaped_out')
            for bad_out_dir in bad_out_dirs:
                with self.subTest(command='build', out_dir=bad_out_dir):
                    m = dict(base)
                    m['build'] = {'out_dir': bad_out_dir}
                    manifest_path.write_text(json.dumps(m), encoding='utf-8')
                    b = run_cli('build', str(proj))
                    self.assertNotEqual(b.returncode, 0)
                    self.assertIn('build.out_dir', b.stderr)
                    self.assertFalse(outside_dir.exists())
                with self.subTest(command='package-ui', out_dir=bad_out_dir):
                    p = run_cli('package-ui', str(proj))
                    self.assertNotEqual(p.returncode, 0)
                    self.assertIn('build.out_dir', p.stderr)

            for bad_init_entry in ('../escaped.json', str(td_path / 'escaped.json'), 'src/../escaped.json'):
                with self.subTest(command='init', entry=bad_init_entry):
                    bad_dir = td_path / 'bad'
                    bad_init = run_cli('init', str(bad_dir), '--name', 'bad', '--entry', bad_init_entry)
                    self.assertNotEqual(bad_init.returncode, 0)
                    self.assertIn('entry', bad_init.stderr)
                    self.assertFalse(bad_dir.exists())
                    self.assertFalse((td_path / 'escaped.json').exists())

    def test_symlink_escape_rejected_in_init_build_and_package_ui(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            outside_dir = td_path / 'outside'
            outside_dir.mkdir()
            outside_entry = outside_dir / 'outside.nova.json'
            outside_entry.write_text(json.dumps(valid_module()), encoding='utf-8')
            outside_out = td_path / 'outside_out'
            outside_out.mkdir()

            # init: symlinked parent directory escapes the project root
            init_proj = td_path / 'init_demo'
            init_proj.mkdir()
            os.symlink(outside_dir, init_proj / 'src', target_is_directory=True)
            bad_init = run_cli('init', str(init_proj), '--name', 'init_demo', '--entry', 'src/new.nova.json', '--force')
            self.assertNotEqual(bad_init.returncode, 0)
            self.assertIn('entry', bad_init.stderr)
            self.assertFalse((outside_dir / 'new.nova.json').exists())

            # build/package-ui: symlinked entry file escapes the project root
            proj = td_path / 'demo'
            r = run_cli('init', str(proj), '--name', 'demo')
            self.assertEqual(r.returncode, 0, r.stderr)
            manifest_path = proj / 'nova.project.json'
            base = json.loads(manifest_path.read_text(encoding='utf-8'))
            os.symlink(outside_entry, proj / 'entry_link.json')
            m = dict(base)
            m['entry'] = 'entry_link.json'
            manifest_path.write_text(json.dumps(m), encoding='utf-8')
            b = run_cli('build', str(proj))
            self.assertNotEqual(b.returncode, 0)
            self.assertIn('entry', b.stderr)
            self.assertIn('escapes', b.stderr)
            p = run_cli('package-ui', str(proj))
            self.assertNotEqual(p.returncode, 0)
            self.assertIn('entry', p.stderr)
            self.assertIn('escapes', p.stderr)

            # build/package-ui: symlinked out_dir escapes the project root
            os.symlink(outside_out, proj / 'out_link', target_is_directory=True)
            m = dict(base)
            m['build'] = {'out_dir': 'out_link'}
            manifest_path.write_text(json.dumps(m), encoding='utf-8')
            b = run_cli('build', str(proj))
            self.assertNotEqual(b.returncode, 0)
            self.assertIn('build.out_dir', b.stderr)
            self.assertIn('escapes', b.stderr)
            self.assertFalse((outside_out / 'build.json').exists())
            p = run_cli('package-ui', str(proj))
            self.assertNotEqual(p.returncode, 0)
            self.assertIn('build.out_dir', p.stderr)
            self.assertIn('escapes', p.stderr)


if __name__ == '__main__':
    unittest.main()
