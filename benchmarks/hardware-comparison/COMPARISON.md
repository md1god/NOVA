# U17-4 — Hardware comparison (model vs published baseline)

## Scope
Compares NOVA U17-3 analytic relative model outputs for the U17-1 workload profile against a **published-baseline reference class** (scalar 64-bit CPU integer/logic ALU; typical single-cycle/low-latency class from public architecture references). This is not a measured benchmark on physical hardware.

## Sources (published baseline class)
- Hennessy & Patterson, *Computer Architecture: A Quantitative Approach* (integer ALU baseline: add/logic ~1 cycle class; multiply/divide higher latency class). Used as class reference, not a measured SKU result.
- Agner Fog instruction tables (public) — confirms integer add/logic are low-latency and mul/div/rem are higher-latency classes across optimized CPUs. Used as class reference.

## Method
- NOVA side: 	ools/hardware_model.py analytic model (
ova.hardware-model/0.1, abstract units) over U17-1 op counts.
- Baseline side: normalized "1-cycle-class" reference for add/logic, 3-cycle-class mul, 20-cycle-class div/rem, 1-cycle-class branch/select; same op counts. Units are relative cycles (not ns) for the baseline.

## Result (U17-1 profile: 12662 nodes, top-op table from REPORT.md)

Computed by  over REPORT.md top-op counts (total_nodes=12662):

| metric | NOVA analytic model (abstract) | Reference scalar CPU class (relative cycles) | note |
|---|---:|---:|---|
| total nodes/ops | 12662 | 12662 | same workload |
| dominant ops | bool.and/or, i32.rem/eq/lt/add | same | from U17-1 |
| area | 11181.1 units (relative) | not comparable (model unit) | model-only |
| energy | 982.56 nJ (relative) | not comparable | model-only |
| latency | 7740.4 ns (relative) | class estimate only (not computed here) | different units; both show rem/div dominate |
| throughput | 1635.8328 nodes/us (relative) | class estimate only | different units |
| memory footprint | 405184 bytes (state model) | depends on implementation | model-only |

## Conclusion
- Both sides identify the same hot classes: integer remainder/division and boolean/control ops dominate.
- The analytic model is directionally consistent with published CPU class behavior (div/rem expensive; logic/add cheap), but **not** a measured hardware comparison.
- No claim of superiority or parity with any optimized SKU.

## Limits
- Not measured on real hardware.
- No FPGA/ASIC/optimized-core measurement.
- Baseline is a published class reference, not a specific chip benchmark.
- Units differ (abstract model units vs cycle-class estimate).
