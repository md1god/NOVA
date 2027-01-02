import tempfile, unittest, hashlib
from pathlib import Path
from nova.packages import ContentAddressedStore

class PackageStoreTests(unittest.TestCase):
    def test_put_repairs_corrupted_blob(self):
        with tempfile.TemporaryDirectory() as td:
            store = ContentAddressedStore(td)
            data = b"hello"
            digest = store.put(data)
            p = Path(td) / digest
            p.write_bytes(b"corrupted")
            digest2 = store.put(data)
            self.assertEqual(digest2, digest)
            self.assertEqual(store.get(digest), data)

if __name__ == "__main__":
    unittest.main()
