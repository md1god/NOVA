# BOOTSTRAP TRUST (U15-6 slice)

## Scope (verified)
- Stage1: Rust subset (ootstrap/rust) built+tested by cargo test (lit/add/sub/mul/eq).
- Stage2: NOVA subset (ootstrap/nova/core_subset.nova) parsed+executed by reference runtime.
- Orchestrator: 	ools/nova_bootstrap.py runs stages and compares expected outputs.
- Rebuild/reproducibility slice: python3 tools/nova_bootstrap.py rebuild --json runs twice and compares normalized reports (same environment).

## What this proves
- The minimal shared subset produces expected outputs across the two bootstrap slices and the reference runtime in the same environment.
- The normalized bootstrap report is stable across two runs in the same environment.

## What is still trusted / not proven
- Host toolchains are trusted: Python runtime, rustc/cargo, host C compiler/OS.
- No self-hosted NOVA compiler compiling itself.
- No cross-environment reproducibility proof (only same-env repeat). 
- No bit-identical compiler artifact chain.
- Subset only; not full NOVA language/bootstrap.

## Evidence
- 	ests/test_bootstrap_integration.py
- 	ests/test_bootstrap_rebuild.py
- 	ests/test_bootstrap_reproducibility.py
