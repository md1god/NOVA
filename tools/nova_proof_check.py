#!/usr/bin/env python3
\"\"\"CLI for the bounded U12-2 proof checker.\"\"\"
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from nova.proof_checker import check_proof, check_proof_artifact


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=\"Check a bounded NOVA proof artifact/derivation.\")
    p.add_argument(\"path\", help=\"Path to JSON proof artifact or proof object\")
    p.add_argument(\"--mode\", choices=[\"artifact\", \"proof\"], default=\"artifact\")
    args = p.parse_args(argv)
    data = json.loads(Path(args.path).read_text(encoding=\"utf-8\"))
    report = check_proof_artifact(data) if args.mode == \"artifact\" else check_proof(data)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report.get(\"status\") == \"checked\" else 1


if __name__ == \"__main__\":
    raise SystemExit(main())
