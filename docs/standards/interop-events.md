# Interoperability Events (U18-5)

This document establishes NOVA interoperability events: repeatable, evidence-backed checkpoints where implementations/surfaces are exercised against the same fixtures and results are recorded.

## Event types
- **Independent implementation check**: two or more independent implementations run the same published fixture set; results are compared.
- **Interop surface check**: a declared interop surface (FFI/ABI/WASM/CLI/format) is exercised by a producer and a consumer with recorded evidence.

## Required record (per event)
Each event record is a JSON file under docs/standards/interop-events/ with:
- id (string)
- date (YYYY-MM-DD)
- 	ype (independent-implementation | interop-surface)
- surfaces (list of surface names)
- participants (list; implementation/tool names, not people PII)
- ixtures (list of fixture/test identifiers or paths)
- evidence (list of commands/reports/artifact paths)
- esult (pass | ail | partial)
- 
otes (string)

## Cadence / establishment
- Run at least one interop-surface check per release candidate that changes an interop surface.
- Run an independent-implementation check when a second independent implementation claims conformance for a shared surface.
- Results are committed to the repo as records; failures block the claimed surface from being marked interoperable.

## Current established record
- docs/standards/interop-events/2026-12-31-wasm-interop-slice.json — internal interop-surface check for the WASM/CLI fixture surface using existing in-repo tests (see record).
