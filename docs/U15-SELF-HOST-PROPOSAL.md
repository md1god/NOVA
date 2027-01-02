# U15 Self-hosting proposal (compiler subset)

Status: proposal (no completion claim). Old programs/receipts must remain unchanged.

## Current bootstrap reality
- `bootstrap/rust/src/lib.rs` + `bootstrap/nova/core_subset.nova` implement a tiny eval subset (`lit/add/sub/mul/eq`), exercised by `tools/nova_bootstrap.py` and tests.
- This is **not** a NOVA compiler and **not** self-hosting.

## Target (smallest useful compiler subset)
A compiler subset that reads a restricted `.nova` source and emits canonical NOVA graph JSON for that same subset.

Subset v0 (proposed):
- module/graph headers
- `input` (i32/bool) and `out`
- `const` (i32/bool)
- node calls to a whitelisted op set (`core.i32.add.checked`, `sub.checked`, `mul.checked`, `eq`, `const`, bool eq) with explicit args
- deterministic JSON emission (canonical key order already used by runtime)

Explicitly out of subset v0: enums/match/handle/fn/repeat/contracts/capabilities/arrays/strings/files.

## What NOVA Text lacks for writing this compiler in NOVA
1. **Strings / bytes as first-class data**: no string type/literals/ops in NOVA Text; compiler needs token/text handling.
2. **Collections**: no list/array/map value constructors or indexing in NOVA Text for token/AST storage.
3. **Runtime loops / iteration**: `repeat` is compile-time unroll only; compiler needs runtime iteration over input length/tokens.
4. **File input**: no text-level file read capability binding for source loading (runtime has file capabilities, but text surface is missing a safe, explicit path).
5. **Structured records/variants for AST**: enums exist but are tag-only (i32); no payload-carrying variants/records.
6. **Parsing helpers**: char classification, slicing, integer parsing/formatting as NOVA ops.
7. **Deterministic error surface**: compiler needs structured, stable error values (line/col/message) without changing existing error behavior.

## Small PR plan (each PR: one feature/slice, tests, full suite, CI green)
1. **Docs/proposal** (this doc) + backlog entries.
2. **String/bytes minimal surface**: add a narrow string/bytes literal+ops slice only if it does not change existing program meanings; negative tests for old receipts/programs unchanged.
3. **Runtime loop/scan primitive** (bounded) for iteration over bytes/arrays; preserves existing `repeat` semantics.
4. **Collection/record slice** for AST nodes (minimal).
5. **Compiler subset in Rust** (`bootstrap/compiler/`): parse subset v0 -> canonical graph JSON; golden tests.
6. **Compiler subset in NOVA**: same subset, same golden vectors.
7. **Bootstrap build/rebuild/compare** (`tools/nova_bootstrap.py` extension): build NOVA compiler with trusted compiler, rebuild with built compiler, compare outputs; run in CI on Linux/macOS/Windows.
8. **Evidence doc** with commands, hashes, CI runs.

## Safety rules
- Old programs and receipts unchanged (golden/regression tests).
- No new semantics for existing valid programs.
- No payments/cloud resources.
- Mark complete only with evidence.

## Evidence required for U15 completion claims
- U15-1: systems-language compiler subset + build/run tests.
- U15-2: same subset in NOVA + executable tests.
- U15-3: build NOVA compiler with trusted bootstrap compiler (recorded).
- U15-4: rebuild with newly built compiler (recorded).
- U15-5: compare outputs across Linux/macOS/Windows CI runners (recorded).
