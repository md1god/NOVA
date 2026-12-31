import unittest

from nova.backends.backend_probe import BackendProbe, probe_all


class NativeBackendPrototypeTests(unittest.TestCase):
    def test_probe_all_shape(self):
        probes = probe_all()
        self.assertEqual([p.name for p in probes], ['llvm','mlir','cranelift'])
        for p in probes:
            p.validate()

    def test_invalid(self):
        with self.assertRaises(ValueError):
            BackendProbe('gcc', False).validate()


if __name__ == '__main__':
    unittest.main()
