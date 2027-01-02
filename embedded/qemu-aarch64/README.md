# U16 minimal QEMU AArch64 prototype

Smallest real bare-metal prototype: boots on `qemu-system-aarch64 -machine virt`, writes `NOVA_QEMU_OK` to UART0, then halts.

## Build/run (local/CI)
```bash
sudo apt-get install -y gcc-aarch64-linux-gnu qemu-system-arm make
cd embedded/qemu-aarch64
make clean all
timeout 10s qemu-system-aarch64 -machine virt -cpu cortex-a57 -nographic -kernel kernel.elf -serial mon:stdio || true
```

CI workflow template: `embedded/qemu-aarch64/ci-qemu.yml` (move to `.github/workflows/qemu-aarch64-prototype.yml` by maintainer; workflow-path permission required).
