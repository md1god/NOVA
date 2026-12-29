# DOCS-ARABIC-UTF8

## Acceptance criteria
- [ ] No corrupted Arabic placeholder sequences (`?` repeated 4 times) remain in `README.md`, `FINDINGS.md`, or `docs/changes/*.md`.
- [ ] Rewritten Arabic lines preserve the original meaning/evidence and remain consistent with adjacent English text.
- [ ] Files are saved as UTF-8 (no encoding corruption introduced).
- [ ] `python3 -m py_compile` not applicable (docs-only); diff-guard passes with no unjustified hits.

## Evidence
- `rg -n "\?\?\?\?" README.md FINDINGS.md docs/changes` returns no matches after fix.

## Evidence
- `python3` scan after fix: no corrupted placeholder sequences (`?` x4) remain in `README.md`, `FINDINGS.md`, or `docs/changes/*.md`.
- Corrupted duplicate/suffix Arabic fragments removed; adjacent English meaning preserved.
- Files written as UTF-8.

STATUS: complete
