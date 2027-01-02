# BLOCKED / needs external evidence

Tasks not marked complete because they require an independent party, real hardware, paid/cloud resources I cannot use, or a large scope that cannot be honestly closed by a small code slice. Evidence/what is needed is listed so work can resume.

## Needs real hardware / human-run evidence
- GPU-bound tasks (CUDA/Metal/ROCm/WebGPU performance or device conformance): need a human-run result. Colab evidence notebook: `docs/colab/gpu_benchmarks.ipynb` (run on Colab GPU runtime and paste full output/logs). Tasks remain PARTIAL until real output is attached.
- Android/iOS native packaging/signing/device runtime: needs real device/SDK signing; CI can build some artifacts but device acceptance is external.
- Hardware-backed keystore / Secure Enclave / TPM claims: need real hardware.
- Performance claims above CI runners (SIMD/AVX-512/GPU throughput, memory contention on target machines): need target hardware measurements.

## Needs independent party / external review
- Independent security audit / third-party review tasks: cannot self-certify.
- Formal proofs/certification claims requiring external verification: need independent checker/reviewer.

## Needs external services / credentials (not used)
- Payments, cloud resources, app store publishing, signing keys not in repo: not performed.

## Needs maintainer workflow-file permission
- The API token cannot push `.github/workflows/*`. Templates are in-repo and must be copied by a maintainer:
  - `mobile/android/ci-android-emulator.yml` -> `.github/workflows/android-emulator.yml` (APK artifact + Android emulator smoke test on GitHub Actions). A prebuilt debug APK is already shipped at `mobile/android/dist/nova-demo-debug.apk` and was installed/launched on a local emulator in the Codespace; Actions emulator evidence is still pending.
  - `embedded/qemu-aarch64/ci-qemu.yml` -> `.github/workflows/qemu-aarch64-prototype.yml` (build + run bare-metal QEMU prototype in CI). Local Codespace build + QEMU 8.2.2 execution evidence exists (UART markers `NOVA_SVC_BEFORE`, `NOVA_SVC_OK`, `NOVA_QEMU_OK`); CI evidence is pending.
  - `tools/ci-bootstrap-compare.yml` -> `.github/workflows/bootstrap-compare.yml` (Linux/macOS/Windows bootstrap rebuild-compare + report artifacts). No cross-runner CI run yet.

## Large / partially closeable (keep PARTIAL)
- U15-2..U15-5: #723 added bounded runtime loops over str/bytes state; #724 added bounded str/bytes ops; file input/records/variants already exist. Still missing: a real (non-hardcoded) NOVA-in-NOVA compiler subset program + tests + recorded build/rebuild/compare evidence (U15-3/4). U15-5 cross-runner compare also blocked by workflow move (`tools/ci-bootstrap-compare.yml`).
- U16-1..U16-5: only the minimal AArch64 QEMU prototype + local execution evidence exist; kernel/scheduler/filesystem/userland and CI hardware evidence remain.
- U6-5 binding generator / ABI compatibility matrix: generator+tests exist, but cross-language/platform ABI matrix is incomplete.
- Most S*/U* partial roadmap items: require either platform toolchains, hardware, external datasets, or broad spec+impl work; only small evidenced slices should be PR'd.

## Hardening items not fixed/changed (kept in AUDIT-BACKLOG)
- text.py handle/fails body reading caller nodes (scope leak) — not reproduced; `_check_fn` rejects caller refs in both plain and fails fn bodies and regression `test_fails_fn_body_cannot_read_caller_nodes` covers it. Reopen only with a concrete bypass repro.
- core.load_module string arg silently read as file — CLI depends on string-path behavior; kept as documented by-design risk.
Fixed/verified: text.py `__ret` (#714), `name__local` (#719), `Enum.Variant` non-i32 (#720), fail-guard non-bool (#721).
