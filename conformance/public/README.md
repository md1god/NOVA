# NOVA Public Conformance Suites and Reference Vectors

This directory publishes the NOVA conformance suites and reference vectors as a
public, machine-indexed package.

## Open terms

The conformance suites and reference vectors in this repository are published
under the repository MIT License (`LICENSE`, SPDX: `MIT`). You may use, copy,
modify, publish, distribute, sublicense, and/or sell copies under the MIT terms.
Retain the copyright and permission notice.

No separate proprietary license applies to these public conformance artifacts.

## Contents

`manifest.json` (`nova.public-conformance/0.1`) is the machine-readable index.
It lists the published suites and every reference vector path.

Suites:

- `conformance/valid/` — valid NOVA graph/reference-vector pairs (`*.nova` +
  matching `*.expected.json`) with expected outputs.
- `conformance/invalid/` — invalid cases that must be rejected fail-closed with a
  stable error contract.
- `conformance/property/` — property/metamorphic conformance checks.
- `conformance/compatibility-baseline/` — pinned compatibility baseline
  artifacts.

## Use

- Validate the index: `python3 -m unittest tests.test_public_conformance`
- Run conformance fixtures with the project runner:
  `python3 -m nova.conformance --backend python conformance`

## Scope / limits

- This package indexes reference vectors and suite metadata; it is not a
  certification program, not a third-party audit, and not a claim that every
  future NOVA feature has a public vector.
- The source of truth for vector contents is the files referenced by
  `manifest.json` under `conformance/`.
