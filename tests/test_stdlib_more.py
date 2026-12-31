import os, tempfile, unittest
from nova.stdlib.unicode import normalize_nfkc, is_ascii_text, codepoints
from nova.stdlib.iofiles import read_text, write_text
from nova.stdlib.proc import run
from nova.stdlib.serde import to_json, from_json
from nova.stdlib.testing import assert_eq, assert_raises

class StdlibMoreTests(unittest.TestCase):
    def test_unicode(self):
        self.assertEqual(normalize_nfkc('ﬁ'), 'fi')
        self.assertTrue(is_ascii_text('abc'))
        self.assertFalse(is_ascii_text('é'))
        self.assertEqual(codepoints('AB'), [65,66])
    def test_iofiles(self):
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,'x.txt')
            n=write_text(p,'hi')
            self.assertEqual(n,2)
            self.assertEqual(read_text(p),'hi')
    def test_proc(self):
        r=run([os.sys.executable,'-c','print(1)'])
        self.assertEqual(r['returncode'],0)
        self.assertIn('1', r['stdout'])
    def test_serde(self):
        s=to_json({'b':1,'a':2})
        self.assertEqual(s, '{\"a\":2,\"b\":1}')
        self.assertEqual(from_json(s), {'a':2,'b':1})
    def test_testing_helpers(self):
        assert_eq(1,1)
        assert_raises(ZeroDivisionError, lambda: 1/0)

if __name__=='__main__': unittest.main()
