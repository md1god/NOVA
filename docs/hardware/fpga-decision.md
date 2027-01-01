# FPGA/accelerator decision gate (U17-5)

Decision: **do not prototype FPGA/accelerator now**.

Evidence gate (must be satisfied before spending cost):
- A NOVA workload shows a measured bottleneck on existing hardware after software optimization.
- The hotspot is stable and profiled (not measurement noise).
- A cost/benefit estimate shows FPGA/accelerator advantage over optimized CPU/GPU paths.
- Toolchain, verification, and CI ownership are available.

Current evidence: only software/native comparisons exist; no measured hardware bottleneck justifying FPGA/accelerator prototype cost.

Missing for completion: measured hotspot evidence on real workload, cost justification, and then actual FPGA/accelerator prototype + verification.
