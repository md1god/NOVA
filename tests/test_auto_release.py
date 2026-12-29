import unittest
from nova.core import Capability, execute_module
from nova.pybackend import execute_module_compiled

class AutoReleaseTests(unittest.TestCase):
    def _module(self):
        return {
          "format":"nova.graph/0.1","module":"m","graphs":[
            {"name":"main","capabilities":{"c":"Trace.Write"},"nodes":[
              {"id":"x","op":"core.input","version":1,"inputs":{},"outputs":{"value":"i32"},"attributes":{}},
              {"id":"t","op":"core.i32.trace","version":1,"inputs":{"value":"x.value"},"capability":"c","outputs":{"value":"i32"},"attributes":{}},
            ],"outputs":{"out":"t.value"}},
          ]
        }

    def _handler(self, released):
        class H:
            def __call__(self, value):
                return None
            def close(self):
                released.append('closed')
        return H()

    def test_execute_module_auto_releases_capabilities_on_success(self):
        released = []
        cap = Capability('Trace.Write', self._handler(released))
        out = execute_module(self._module(), "main", capabilities={"c":cap}, inputs={"x":1}, auto_release_capabilities=True)
        self.assertEqual(out, {"out":1})
        self.assertTrue(cap.closed)
        self.assertEqual(released, ['closed'])

    def test_execute_module_auto_releases_capabilities_on_error(self):
        released = []
        mod = {
          "format":"nova.graph/0.1","module":"m","graphs":[
            {"name":"main","capabilities":{"c":"Trace.Write"},"nodes":[
              {"id":"x","op":"core.input","version":1,"inputs":{},"outputs":{"value":"i32"},"attributes":{}},
              {"id":"t","op":"core.i32.trace","version":1,"inputs":{"value":"x.value"},"capability":"c","outputs":{"value":"i32"},"attributes":{}},
              {"id":"z","op":"core.const","version":1,"inputs":{},"outputs":{"value":"i32"},"attributes":{"value":0}},
              {"id":"boom","op":"core.i32.div.checked","version":1,"inputs":{"left":"t.value","right":"z.value"},"outputs":{"value":"i32"},"attributes":{}},
            ],"outputs":{"out":"boom.value"}},
          ]
        }
        cap = Capability('Trace.Write', self._handler(released))
        with self.assertRaises(Exception):
            execute_module(mod, "main", capabilities={"c":cap}, inputs={"x":1}, auto_release_capabilities=True)
        self.assertTrue(cap.closed)
        self.assertEqual(released, ['closed'])

    def test_execute_module_default_does_not_auto_release(self):
        released = []
        cap = Capability('Trace.Write', self._handler(released))
        out = execute_module(self._module(), "main", capabilities={"c":cap}, inputs={"x":1})
        self.assertEqual(out, {"out":1})
        self.assertFalse(cap.closed)
        self.assertEqual(released, [])

    def test_execute_module_compiled_auto_releases_capabilities(self):
        released = []
        cap = Capability('Trace.Write', self._handler(released))
        out = execute_module_compiled(self._module(), "main", capabilities={"c":cap}, inputs={"x":1}, auto_release_capabilities=True)
        self.assertEqual(out, {"out":1})
        self.assertTrue(cap.closed)
        self.assertEqual(released, ['closed'])

    def test_execute_module_compiled_auto_releases_on_cancellation(self):
        released = []
        cap = Capability('Trace.Write', self._handler(released))
        observed = []

        class RecordingHandler:
            def __call__(self, value):
                observed.append(value)

            def close(self):
                released.append("closed")

        cap = Capability('Trace.Write', RecordingHandler())
        with self.assertRaises(Exception) as caught:
            execute_module_compiled(
                self._module(), "main", capabilities={"c": cap}, inputs={"x": 1},
                cancelled=lambda: True, auto_release_capabilities=True,
            )
        self.assertEqual(getattr(caught.exception, "code", None), "nova.cancellation.cancelled")
        self.assertEqual(observed, [])  # cancellation is checked before the effect
        self.assertTrue(cap.closed)
        self.assertTrue(cap.revoked)
        self.assertEqual(released, ["closed"])

    def test_execute_module_compiled_auto_releases_on_error(self):
        released = []
        mod = {
          "format":"nova.graph/0.1","module":"m","graphs":[
            {"name":"main","capabilities":{"c":"Trace.Write"},"nodes":[
              {"id":"x","op":"core.input","version":1,"inputs":{},"outputs":{"value":"i32"},"attributes":{}},
              {"id":"t","op":"core.i32.trace","version":1,"inputs":{"value":"x.value"},"capability":"c","outputs":{"value":"i32"},"attributes":{}},
              {"id":"z","op":"core.const","version":1,"inputs":{},"outputs":{"value":"i32"},"attributes":{"value":0}},
              {"id":"boom","op":"core.i32.div.checked","version":1,"inputs":{"left":"t.value","right":"z.value"},"outputs":{"value":"i32"},"attributes":{}},
            ],"outputs":{"out":"boom.value"}},
          ]
        }
        cap = Capability('Trace.Write', self._handler(released))
        with self.assertRaises(Exception):
            execute_module_compiled(mod, "main", capabilities={"c":cap}, inputs={"x":1}, auto_release_capabilities=True)
        self.assertTrue(cap.closed)
        self.assertEqual(released, ['closed'])

if __name__ == '__main__':
    unittest.main()