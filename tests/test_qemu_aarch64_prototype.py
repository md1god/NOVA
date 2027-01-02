import os, shutil, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "embedded" / "qemu-aarch64"

class QemuAarch64PrototypeTests(unittest.TestCase):
    def test_build_and_run_qemu(self):
        cc = shutil.which("aarch64-linux-gnu-gcc")
        qemu = shutil.which("qemu-system-aarch64")
        if not (cc and qemu):
            self.skipTest("aarch64 toolchain/qemu not available")
        subprocess.check_call(["make", "clean", "all"], cwd=DIR)
        p = subprocess.run(
            ["timeout", "10s", "qemu-system-aarch64", "-machine", "virt", "-cpu", "cortex-a57",
             "-nographic", "-kernel", "kernel.elf", "-serial", "file:serial.log"],
            cwd=DIR, capture_output=True, text=True)
        log = (DIR / "serial.log").read_text(encoding="utf-8", errors="ignore")
        self.assertIn("NOVA_SVC_BEFORE", log)
        self.assertIn("NOVA_SVC_OK", log)
        self.assertIn("NOVA_QEMU_OK", log)

if __name__ == "__main__":
    unittest.main()
