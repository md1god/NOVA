import unittest

from nova.wasm_profiles import BROWSER_PROFILE, WASI_PROFILE, get_profile, profile_for_runtime


class WasmProfilesTests(unittest.TestCase):
    def test_browser_profile(self):
        p = BROWSER_PROFILE
        p.validate()
        self.assertEqual(p.runtime, "browser")
        self.assertIn("memory:linear", p.capabilities)
        self.assertNotIn("fs:read", p.capabilities)

    def test_wasi_profile(self):
        p = WASI_PROFILE
        p.validate()
        self.assertEqual(p.runtime, "wasi")
        self.assertIn("fs:read", p.capabilities)
        self.assertTrue(p.deterministic)

    def test_lookup(self):
        self.assertIs(get_profile("browser-core-v1"), BROWSER_PROFILE)
        self.assertIs(profile_for_runtime("wasi"), WASI_PROFILE)
        with self.assertRaises(KeyError):
            get_profile("nope")


if __name__ == "__main__":
    unittest.main()
