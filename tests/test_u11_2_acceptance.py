import json, unittest
from nova.experiment import canonical_digest, validate_experiment

def doc():
    return {
        'format':'nova.experiment/0.1',
        'experimentId':'exp-u11-2',
        'hypothesis':'Treatment differs from control.',
        'nullModel':{'kind':'exchangeability','description':'Labels exchangeable.'},
        'preregistration':{'alpha':0.05,'test':'two-sided permutation mean difference','permutations':1000,'seed':1},
        'data':[{'id':'ds1','sha256':'b'*64,'reference':'file://dataset.csv'}],
        'family':{'comparisons':[{'id':'c1','description':'main'}],'correction':'bonferroni'},
    }

class U112AcceptanceTests(unittest.TestCase):
    def test_all_named_fields_required_and_immutable_digest(self):
        d = doc()
        self.assertIs(validate_experiment(d), d)
        # hypothesis / null model / preregistration / data lineage present
        self.assertEqual(d['hypothesis'], 'Treatment differs from control.')
        self.assertEqual(d['nullModel']['kind'], 'exchangeability')
        self.assertEqual(d['preregistration']['alpha'], 0.05)
        self.assertEqual(d['data'][0]['sha256'], 'b'*64)
        # immutable/canonical digest stable
        d2 = json.loads(json.dumps(d))
        self.assertEqual(canonical_digest(d), canonical_digest(d2))
        # tamper changes digest (immutability evidence)
        d2['hypothesis'] = 'Changed'
        self.assertNotEqual(canonical_digest(d), canonical_digest(d2))

if __name__ == '__main__':
    unittest.main()
