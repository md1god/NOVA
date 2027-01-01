# Scientific oracles and cross-language comparison (U11-4)

This directory defines the small deterministic scientific-oracle workload set used by
`tools/scientific_oracles.py`.

## What is checked

- NOVA Core/scientific execution is compared against independent Python/stdlib
  reference values (math/fractions and library reference calls not routed through
  NOVA graph execution).
- Selected scalar cases are cross-compared against Node.js expressions (`--cross-language`).

## Run

```bash
PYTHONPATH=src python3 tools/scientific_oracles.py --check --cross-language --json
python3 benchmarks/scientific/run_oracles.py --json
```

## Files

- `oracles.json` — machine-readable workload manifest.
- `run_oracles.py` — convenience runner that executes the harness and writes/prints a report.

No network, no external packages, no fabricated performance claims. Results are deterministic
for the pinned workload values.