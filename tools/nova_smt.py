#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.smt import check_smt, selected_contracts


def main(argv):
    ap = argparse.ArgumentParser(prog="nova_smt.py", description="SMT integration for selected NOVA contracts")
    ap.add_argument("file", nargs="?", help="Contract spec JSON file (nova.smt/0.1). Omit with --all-selected.")
    ap.add_argument("--all-selected", action="store_true", help="Run built-in selected contracts")
    ap.add_argument("--json", action="store_true", help="JSON output (default)")
    args = ap.parse_args(argv[1:])
    if args.all_selected:
        results = [check_smt(spec) for spec in selected_contracts()]
        out = {"format": "nova.smt.batch/0.1", "results": results}
    else:
        if not args.file:
            ap.error("file is required unless --all-selected is used")
        spec = json.loads(Path(args.file).read_text(encoding="utf-8"))
        out = check_smt(spec)
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))