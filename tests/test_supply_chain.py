import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nova.supply_chain import (
    Dependency, make_lock, make_sbom, provenance,
    sign_digest, verify_signature, TrustPolicy,
)

ROOT = Path(__file__).resolve().parents[1]


class SupplyChainTests(unittest.TestCase):
    def test_lock_deterministic(self):
        deps=[Dependency('b','1.0','1'*64), Dependency('a','0.1','0'*64)]
        a=make_lock(deps); b=make_lock(list(reversed(deps)))
        self.assertEqual(a,b)
        self.assertEqual(len(a['lock_sha256']),64)
        self.assertEqual([d['name'] for d in a['deps']], ['a','b'])

    def test_bad_hash(self):
        with self.assertRaises(ValueError): make_lock([Dependency('a','1','bad')])
        with self.assertRaises(ValueError): Dependency('a','1','g'*64).validate()
        with self.assertRaises(ValueError): sign_digest('g'*64, b'k')

    def test_sbom_and_provenance(self):
        deps=[Dependency('lib','2.0','a'*64, license='Apache-2.0')]
        sbom = make_sbom(deps, name='app', version='0.1.0', license='MIT', vulnerability_advisories=[{'id':'CVE-2026-0001','status':'not_affected','component':'lib'}])
        self.assertEqual(sbom['format'], 'nova-sbom/0.1')
        self.assertEqual(sbom['lock_sha256'], make_lock(deps)['lock_sha256'])
        self.assertEqual(len(sbom['sbom_sha256']), 64)
        self.assertEqual(sbom['license'], 'MIT')
        self.assertIn('MIT', sbom['licenses'])
        self.assertEqual(sbom['components'][0]['license'], 'Apache-2.0')
        self.assertEqual(sbom['vulnerability_advisories'][0]['id'], 'CVE-2026-0001')
        prov = provenance(make_lock(deps), builder='ci', source='git:abc')
        self.assertEqual(prov['format'], 'nova-provenance/0.1')
        self.assertEqual(prov['lock_sha256'], sbom['lock_sha256'])
        self.assertEqual(len(prov['provenance_sha256']), 64)

    def test_sign_and_trust_policy(self):
        lock = make_lock([Dependency('a','1.0','0'*64)])
        sig = sign_digest(lock['lock_sha256'], b'secret', key_id='k1')
        self.assertTrue(verify_signature(sig, b'secret'))
        self.assertFalse(verify_signature(sig, b'wrong'))
        policy = TrustPolicy(trusted_keys={'k1': b'secret'})
        self.assertTrue(policy.verify(sig))
        policy2 = TrustPolicy(trusted_keys={'other': b'secret'})
        self.assertFalse(policy2.verify(sig))

    def test_bad_signature_inputs(self):
        with self.assertRaises(ValueError): sign_digest('short', b'k')
        with self.assertRaises(ValueError): verify_signature({'format':'x','alg':'y'}, b'k')

    def test_provenance_rejects_tampered_lock_digest(self):
        from nova.supply_chain import provenance, make_lock, Dependency
        lock = make_lock([Dependency("a","1.0.0","0"*64)])
        lock["lock_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "does not match|digest"):
            provenance(lock, builder="ci", source="repo")


class NovaSbomCliTests(unittest.TestCase):
    def _run(self, *args, cwd=None):
        cmd = [sys.executable, str(ROOT / 'tools' / 'nova_sbom.py'), *args]
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)

    def test_cli_lock_sbom_provenance_sign_verify_and_repro(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest = {
                'name': 'demo-app',
                'version': '0.1.0',
                'license': 'MIT',
                'licenses': ['MIT', 'Apache-2.0'],
                'vulnerability_advisories': [{'id': 'CVE-2026-0001', 'status': 'not_affected', 'component': 'lib'}],
                'deps': [
                    {'name': 'lib', 'version': '2.0', 'sha256': 'a' * 64, 'license': 'Apache-2.0'},
                    {'name': 'zlib', 'version': '1.0', 'sha256': 'b' * 64, 'license': 'MIT'},
                ],
            }
            manifest_path = tmp / 'manifest.json'
            manifest_path.write_text(json.dumps(manifest), encoding='utf-8')

            lock_path = tmp / 'lock.json'
            p = self._run('lock', str(manifest_path), '--out', str(lock_path), cwd=td)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            lock = json.loads(lock_path.read_text(encoding='utf-8'))
            self.assertEqual(lock['format'], 'nova-lock/0.1')
            self.assertEqual([d['name'] for d in lock['deps']], ['lib', 'zlib'])

            sbom_path = tmp / 'sbom.json'
            p = self._run('sbom', str(manifest_path), '--out', str(sbom_path), cwd=td)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            sbom = json.loads(sbom_path.read_text(encoding='utf-8'))
            self.assertEqual(sbom['format'], 'nova-sbom/0.1')
            self.assertEqual(sbom['license'], 'MIT')
            self.assertEqual(sbom['components'][0]['license'], 'Apache-2.0')
            self.assertEqual(sbom['vulnerability_advisories'][0]['id'], 'CVE-2026-0001')

            prov_path = tmp / 'provenance.json'
            p = self._run('provenance', str(lock_path), '--builder', 'ci', '--source', 'git:abc', '--out', str(prov_path), cwd=td)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            prov = json.loads(prov_path.read_text(encoding='utf-8'))
            self.assertEqual(prov['format'], 'nova-provenance/0.1')
            self.assertEqual(prov['lock_sha256'], lock['lock_sha256'])

            key_path = tmp / 'key.bin'
            key_path.write_bytes(b'secret-key')
            sig_path = tmp / 'lock.sig.json'
            p = self._run('sign', str(lock_path), '--key', str(key_path), '--key-id', 'ci-key', '--out', str(sig_path), cwd=td)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            sig = json.loads(sig_path.read_text(encoding='utf-8'))
            self.assertEqual(sig['format'], 'nova-sig/0.1')
            self.assertEqual(sig['key_id'], 'ci-key')

            p = self._run('verify', str(sig_path), '--artifact', str(lock_path), '--key', str(key_path), '--key-id', 'ci-key', cwd=td)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            verdict = json.loads(p.stdout)
            self.assertTrue(verdict['ok'])

            wrong_key = tmp / 'wrong.bin'
            wrong_key.write_bytes(b'wrong-key')
            p = self._run('verify', str(sig_path), '--artifact', str(lock_path), '--key', str(wrong_key), '--key-id', 'ci-key', cwd=td)
            self.assertNotEqual(p.returncode, 0)
            verdict = json.loads(p.stdout)
            self.assertFalse(verdict['ok'])

            p = self._run('repro-check', str(manifest_path), cwd=td)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            repro = json.loads(p.stdout)
            self.assertTrue(repro['ok'])
            self.assertTrue(repro['lock_match'])
            self.assertTrue(repro['sbom_match'])
            self.assertEqual(repro['lock_sha256'], lock['lock_sha256'])
            self.assertEqual(repro['sbom_sha256'], sbom['sbom_sha256'])

    def test_cli_rejects_tampered_documents(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest = {'name': 'a', 'version': '1', 'deps': [{'name': 'lib', 'version': '1', 'sha256': 'a' * 64}]}
            (tmp / 'm.json').write_text(json.dumps(manifest), encoding='utf-8')
            (tmp / 'key').write_bytes(b'k')
            lock = tmp / 'lock.json'
            sbom = tmp / 'sbom.json'
            sig = tmp / 'sig.json'
            for args in (('lock', 'm.json', '--out', 'lock.json'), ('sbom', 'm.json', '--out', 'sbom.json'),
                         ('sign', 'lock.json', '--key', 'key', '--out', 'sig.json')):
                self.assertEqual(self._run(*args, cwd=td).returncode, 0, args)
            ok = self._run('repro-check', 'm.json', '--expect-lock', 'lock.json', '--expect-sbom', 'sbom.json', cwd=td)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

            # a different but internally consistent document is not what was signed
            other = tmp / 'other.json'
            other.write_text(sbom.read_text(encoding='utf-8'), encoding='utf-8')
            p = self._run('verify', str(sig), '--artifact', str(other), '--key', 'key', cwd=td)
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)

            lock.write_text(lock.read_text(encoding='utf-8').replace('"lib"', '"evil"'), encoding='utf-8')
            for args in (('sign', 'lock.json', '--key', 'key'),
                         ('verify', 'sig.json', '--artifact', 'lock.json', '--key', 'key'),
                         ('provenance', 'lock.json', '--builder', 'b', '--source', 's')):
                p = self._run(*args, cwd=td)
                self.assertEqual(p.returncode, 2, args)
                self.assertIn('does not match', p.stderr)
            p = self._run('repro-check', 'm.json', '--expect-lock', 'lock.json', cwd=td)
            self.assertEqual(p.returncode, 1)
            self.assertFalse(json.loads(p.stdout)['published_match'])


if __name__ == '__main__':
    unittest.main()
