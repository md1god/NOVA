# U16 minimal QEMU AArch64 prototype

Smallest real bare-metal prototype: boots on `qemu-system-aarch64 -machine virt`,
installs an AArch64 exception vector table (`VBAR_EL1`), handles an `SVC #0` from
Current EL (prints `NOVA_SVC_OK` over UART0 and returns via `ERET`), writes
`NOVA_QEMU_OK` to UART0, then halts.

Expected UART output:
```
NOVA_SVC_BEFORE
NOVA_SVC_OK
NOVA_QEMU_OK
```

## Build/run (local/CI)
```bash
sudo apt-get install -y gcc-aarch64-linux-gnu qemu-system-arm make
cd embedded/qemu-aarch64
make clean all
timeout 10s qemu-system-aarch64 -machine virt -cpu cortex-a57 -nographic -kernel kernel.elf -serial file:serial.log || true
grep NOVA_QEMU_OK serial.log
```

Evidence recorded in the Codespace on 2026-01-02 (aarch64-linux-gnu-gcc, QEMU 8.2.2):
`tests.test_qemu_aarch64_prototype` passed and the captured serial output contained
`NOVA_SVC_BEFORE`, `NOVA_SVC_OK`, `NOVA_QEMU_OK`.

CI workflow template: `embedded/qemu-aarch64/ci-qemu.yml` (move to `.github/workflows/qemu-aarch64-prototype.yml` by maintainer; workflow-path permission required).
