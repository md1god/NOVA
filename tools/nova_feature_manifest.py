#!/usr/bin/env python3
"""Generate docs/FEATURE-STATUS.json from live registry and conformance evidence.

Operation counts come from the live operation-passport builder (which probes the
Core, browser, WASM and Native C11 registries), and conformance counts come from
the recorded v0.1 compatibility baseline. The declarative feature descriptions
live in src/nova/catalog.py so the manifest has one reviewed source of truth.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tools"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from nova.catalog import (  # noqa: E402
    FEATURE_STATUS_AS_OF,
    build_feature_manifest,
    collect_feature_evidence,
)
from generate_support_matrix import build_passports  # noqa: E402

DEFAULT_PATH = ROOT / "docs" / "FEATURE-STATUS.json"
BASELINE_PATH = ROOT / "conformance" / "compatibility-baseline" / "v0.1-baseline.json"


def load_conformance_baseline(path: Path = BASELINE_PATH) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def render_manifest(as_of: str = FEATURE_STATUS_AS_OF) -> str:
    passports = build_passports()
    conformance = load_conformance_baseline()
    evidence = collect_feature_evidence(passports, conformance)
    manifest = build_feature_manifest(evidence, as_of=as_of)
    return json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail if the feature manifest is stale; do not write",
    )
    parser.add_argument(
        "--path",
        type=Path,
        default=DEFAULT_PATH,
        help="manifest path (default: docs/FEATURE-STATUS.json)",
    )
    parser.add_argument(
        "--as-of",
        default=FEATURE_STATUS_AS_OF,
        help="snapshot date recorded in the manifest",
    )
    args = parser.parse_args(argv)
    try:
        expected = render_manifest(args.as_of)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"feature manifest generation failed: {exc}", file=sys.stderr)
        return 2
    if args.check:
        if not args.path.exists() or args.path.read_text(encoding="utf-8") != expected:
            print(f"stale generated feature manifest: {args.path}", file=sys.stderr)
            return 1
        print("feature manifest is current")
        return 0
    args.path.parent.mkdir(parents=True, exist_ok=True)
    args.path.write_text(expected, encoding="utf-8")
    print(f"wrote {args.path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
