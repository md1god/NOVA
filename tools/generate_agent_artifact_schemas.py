#!/usr/bin/env python3
"""Generate or check the closed NOVA agent artifact JSON Schemas (U14-2)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nova.agent_artifacts import ARTIFACT_KINDS, artifact_schema  # noqa: E402

DEFAULT_DIR = ROOT / "schemas" / "agent"


def schema_filename(kind: str) -> str:
    return f"agent-artifact-{kind}-0.1.schema.json"


def render_schema(kind: str) -> str:
    return json.dumps(artifact_schema(kind), ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if checked-in schemas are stale")
    parser.add_argument("--out", type=Path, default=DEFAULT_DIR, help="output schema directory")
    args = parser.parse_args(argv)
    if args.check:
        stale = []
        for kind in ARTIFACT_KINDS:
            path = args.out / schema_filename(kind)
            expected = render_schema(kind)
            if not path.exists() or path.read_text(encoding="utf-8") != expected:
                stale.append(path.name)
        if stale:
            print("stale agent artifact schemas: " + ", ".join(stale), file=sys.stderr)
            return 1
        print("agent artifact schemas are current")
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    for kind in ARTIFACT_KINDS:
        path = args.out / schema_filename(kind)
        path.write_text(render_schema(kind), encoding="utf-8")
    print(f"wrote {len(ARTIFACT_KINDS)} agent artifact schemas to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
