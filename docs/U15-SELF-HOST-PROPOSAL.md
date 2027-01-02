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
Audited against current `src/nova/text.py` + `src/nova/core.py` + `src/nova/loops.py`:
Already available (no new feature needed): `str`/`bytes` scalar types and string literals, array literals (flat),
`fn` helpers, `struct`/`enum`/`match`, imports, and bounded `core.loop.fold` runtime loops over i32 state.

Still missing for a compiler-in-NOVA:
1. **String/byte operations**: only `core.str.eq` and `core.str.normalize_arabic.arabic_1` exist; no concat, length, slice, char-code/classification, or integer parsing/formatting.
2. **Collections/records with data-dependent mutation or indexing**: no runtime-indexed array/bytes reads/writes or payload-carrying variants; `core.loop.fold` state is scalar-only.
3. **Text-level source input**: runtime has capability-gated file primitives, but NOVA Text has no explicit, safe source-read binding for compiler input.
4. **Structured diagnostics**: compiler errors need stable structured line/col/message values without changing existing error semantics.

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
