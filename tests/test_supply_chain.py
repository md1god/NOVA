import unittest
from nova.supply_chain import (
    Dependency, make_lock, make_sbom, provenance,
    sign_digest, verify_signature, TrustPolicy,
)

class SupplyChainTests(unittest.TestCase):
    def test_lock_deterministic(self):
        deps=[Dependency('b','1.0','1'*64), Dependency('a','0.1','0'*64)]
        a=make_lock(deps); b=make_lock(list(reversed(deps)))
        self.assertEqual(a,b)
        self.assertEqual(len(a['lock_sha256']),64)
        self.assertEqual([d['name'] for d in a['deps']], ['a','b'])

    def test_bad_hash(self):
        with self.assertRaises(ValueError): make_lock([Dependency('a','1','bad')])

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

if __name__=='__main__': unittest.main()
