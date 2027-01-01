# S2-4-EXPLORER-STRUCTURAL-CONFORMANCE

## Acceptance criteria
- [x] Reproduce Explorer structural permutation algorithm in NOVA (Python port) matching MDM1.org `text-observatory-structural-test.js` algorithm: FNV-1a seed hash (offset 2166136261, prime 16777619, zero => 0x9e3779b9), xorshift32 (13,17,5), Fisher-Yates from end.
- [x] Commit fixture with inputs and expected numbers produced by Explorer's own JS code.
- [x] Commit script in `tools/` that regenerates fixture from a local MDM1.org checkout.
- [x] Tests verify Python port matches Explorer-produced fixture and key algorithm vectors.

## Evidence
- Codespace `humble-invention-97xqqwggw5jv37w9r` (`/workspaces/NOVA`), branch `agent/cs/s2-4-explorer-structural`.
- Fixture generated from Explorer's own JS (`Explorer/research/text-observatory.js` + `text-observatory-structural-test.js`) via Node on a synthetic corpus (3 surahs, 15 ayahs, 199 permutations, seed `20261220`).
- `PYTHONPATH=src python3 -m unittest tests.test_explorer_structural_conformance -v` -> 7 tests OK.
- Regeneration: `node tools/generate_explorer_structural_fixture.mjs /path/to/MDM1.org`.

## Limits
- Conformance is proven on a committed synthetic fixture (finite case), not on the full Quran corpus or every possible corpus.
- The Python module is a deterministic conformance port; it is not wired as a core NOVA VM opcode/effect.
- No model is called by NOVA.

STATUS: partial
