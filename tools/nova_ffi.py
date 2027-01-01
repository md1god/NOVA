#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.ffi.codegen import generate_bindings, validate_spec


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Generate NOVA C/Python/TypeScript FFI bindings and ABI contract.")
    parser.add_argument("spec", help="Path to a nova.ffi-spec/0.1 JSON file")
    parser.add_argument("--out-dir", "-o", required=True, help="Directory for generated binding files")
    args = parser.parse_args(argv)
    try:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        validate_spec(spec)
        outputs = generate_bindings(spec)
        out_dir = Path(args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for filename, content in outputs.items():
            (out_dir / filename).write_text(content, encoding="utf-8", newline="\n")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"nova-ffi: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"generated": sorted(outputs), "output_dir": str(out_dir)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
