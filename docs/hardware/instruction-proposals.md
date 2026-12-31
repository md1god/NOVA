# U17-2 — Optional instruction/accelerator proposals (research)

Grounded in U17-1 static workload analysis (`benchmarks/hardware-workloads/REPORT.md`, 28 real workloads, 12662 nodes, 47 op ids).

## Proposal rules
- Proposals are **optional** extensions; Core semantics must remain valid without them.
- No claim of hardware speedup without measurement on a real implementation.
- Every extension must have a deterministic software fallback.

## Candidates (from observed hot ops)

| candidate | observed basis | proposed extension | fallback | risk/limit |
|---|---|---|---|---|
| `nova.ext.i32.checked_alu` | i32 add/eq/lt/rem/mul appear across many workloads (high prevalence/count) | fused checked i32 ALU op with trap/flag on overflow/div0 | existing `core.i32.*` ops | only helps i32-heavy code; needs overflow semantics parity |
| `nova.ext.i64.checked_alu` | i64 add/mul/div/sub/eq/le repeated | checked i64 ALU group | existing `core.i64.*` ops | wider datapath/cost; same semantics requirement |
| `nova.ext.loop.step` | `core.loop.fold` present in 4 workloads; loop bodies dominated by integer checks | loop-step micro-op (index compare + increment + branch) | current loop fold | limited to bounded fold shape; no general loop |
| `nova.ext.bool.reduce` | bool and/or/select common in control-heavy workloads | small boolean reduction/select unit | existing bool ops | low impact alone; may combine with loop/compare |
| `nova.ext.memcopy.bounds` (deferred) | bytes workload low (1) in sample | bounded memcpy/fill with explicit length | bytes ops / host | insufficient prevalence in current sample; defer |

## Non-proposals (insufficient evidence)
- Vector/GPU tensor ISA extensions: current sample is mostly scalar/integer control; X-3 tensor ops exist but workload prevalence not measured by U17-1 sample.
- Crypto/audio DSP accelerators: no observed workload basis.

## Next evidence needed
- Runtime profiles (not only static counts) on representative targets.
- Cost model / cycle estimates for checked ALU and loop-step.
- Conformance tests proving extension == fallback semantics.
