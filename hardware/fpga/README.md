# U17-5 FPGA/accelerator gate

## Status: NO-GO (prototype not justified)

## Evidence reviewed
- U17-1: static workload analysis (enchmarks/hardware-workloads/REPORT.md) identifies hot scalar integer/bool ops.
- U17-2: optional extension proposals only; no measured hardware speedup.
- U17-3: analytic relative cost model only (not RTL/silicon measurement).
- U17-4: model-vs-published-class comparison only; not measured on real optimized hardware.

## Gate decision
No FPGA/accelerator prototype is justified at this stage because:
- no measured baseline on real hardware exists;
- no measured NOVA-core hotspot on real workloads justifies nontrivial FPGA/ASIC cost;
- U17-3/U17-4 are model/class evidence, insufficient to justify fabrication/prototype spend.

## What would justify a prototype
- measured workload/profile on real targets showing stable hotspot;
- model calibrated against measured baseline;
- cost/benefit estimate showing meaningful gain over optimized CPU/GPU/ASIC alternatives;
- explicit owner/budget/hardware availability.

## Scaffold
This directory is a placeholder gate only. No RTL/bitstream/prototype exists.
