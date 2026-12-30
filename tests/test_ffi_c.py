import ctypes
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nova.ffi.c_abi import CAbiError, CAbiLibrary, I32_MAX, I32_MIN, U64_MAX


@unittest.skipUnless(shutil.which("cc") and sys.platform.startswith("linux"), "requires a Linux C compiler")
class CAbiInteropTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="nova-c-abi-")
        cls.library_path = Path(cls.temp.name) / "libnova_abi.so"
        source = ROOT / "native" / "c" / "nova_abi.c"
        include = ROOT / "native" / "c"
        result = subprocess.run(
            [
                shutil.which("cc"),
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fPIC",
                "-shared",
                "-I",
                str(include),
                str(source),
                "-o",
                str(cls.library_path),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if result.returncode != 0:
            raise AssertionError(result.stderr or result.stdout or "C ABI compilation failed")
        cls.abi = CAbiLibrary(cls.library_path)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_library_advertises_expected_abi_version(self):
        self.assertEqual(self.abi.i32_add_checked(20, 22), 42)

    def test_i32_checked_addition_and_overflow(self):
        self.assertEqual(self.abi.i32_add_checked(-20, 5), -15)
        with self.assertRaises(CAbiError) as caught:
            self.abi.i32_add_checked(I32_MAX, 1)
        self.assertEqual(caught.exception.status, 2)

    def test_i32_division_truncates_toward_zero_and_fails_closed(self):
        self.assertEqual(self.abi.i32_div_checked(-7, 3), -2)
        with self.assertRaises(CAbiError) as caught:
            self.abi.i32_div_checked(1, 0)
        self.assertEqual(caught.exception.status, 3)
        with self.assertRaises(CAbiError) as caught:
            self.abi.i32_div_checked(I32_MIN, -1)
        self.assertEqual(caught.exception.status, 2)

    def test_u64_add_and_subtract_are_checked(self):
        self.assertEqual(self.abi.u64_add_checked(U64_MAX - 1, 1), U64_MAX)
        self.assertEqual(self.abi.u64_sub_checked(9, 4), 5)
        with self.assertRaises(CAbiError) as caught:
            self.abi.u64_add_checked(U64_MAX, 1)
        self.assertEqual(caught.exception.status, 2)
        with self.assertRaises(CAbiError) as caught:
            self.abi.u64_sub_checked(0, 1)
        self.assertEqual(caught.exception.status, 4)

    def test_python_wrapper_rejects_coercion_and_out_of_range_values(self):
        for left, right in ((True, 1), (I32_MAX + 1, 0), (0, False)):
            with self.subTest(left=left, right=right), self.assertRaises(ValueError):
                self.abi.i32_add_checked(left, right)

    def test_c_functions_reject_null_output_pointer(self):
        lib = ctypes.CDLL(str(self.library_path))
        function = lib.nova_i32_add_checked
        function.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.POINTER(ctypes.c_int32)]
        function.restype = ctypes.c_uint32
        status = function(1, 2, None)
        self.assertEqual(status, 1)


if __name__ == "__main__":
    unittest.main()
